import asyncio
import time
from datetime import datetime
import discord
from discord.ext import commands
from core.database import get_guild_config, update_guild_config
from core.checks import ember_perm, is_owner
from core.logger import log_event


def _can_edit_ticket_panel(user: discord.Member, guild: discord.Guild, panel: dict) -> bool:
    if user.id == guild.owner_id:
        return True
    if panel and user.id == panel.get("creator_id"):
        return True
    cfg = get_guild_config(guild.id)
    if user.id in cfg.get("ticket_editors", []):
        return True
    return False


async def _refresh_panel_message(guild: discord.Guild, panel_key: str, panel: dict, include_edit_btn: bool = True):
    ch = guild.get_channel(panel["channel_id"])
    if not isinstance(ch, discord.TextChannel):
        return
    try:
        msg = await ch.fetch_message(panel["msg_id"])
    except (discord.NotFound, discord.HTTPException):
        return

    embed = discord.Embed(
        title=panel.get("panel_title", "🎫 Support & Verification"),
        description=panel.get("panel_desc", "Click the button below to open a private ticket."),
        color=discord.Color.orange()
    )

    view = discord.ui.View(timeout=None)
    btn_style = discord.ButtonStyle.success if (panel.get("give_role_id") or panel.get("remove_role_id")) else discord.ButtonStyle.primary
    view.add_item(
        discord.ui.Button(
            label=panel.get("button_label", "🎫 Open Ticket")[:80],
            style=btn_style,
            custom_id=f"ember_tkt_open:{panel_key}"
        )
    )
    if include_edit_btn:
        view.add_item(
            discord.ui.Button(
                label="⚙️ Edit Panel",
                style=discord.ButtonStyle.secondary,
                custom_id=f"ember_tkt_edit:{panel_key}"
            )
        )
    await msg.edit(embed=embed, view=view)


# --- MODALS FOR EDITING PANEL ---
class EditPublicPanelModal(discord.ui.Modal, title="📝 Edit Public Panel & Button"):
    panel_title = discord.ui.TextInput(label="Public Embed Title", max_length=100, required=True)
    panel_desc = discord.ui.TextInput(label="Public Embed Message", style=discord.TextStyle.paragraph, max_length=1000, required=True)
    button_label = discord.ui.TextInput(label="Button Label (e.g. 👋 Say Hi to Verify)", max_length=80, required=True)
    channel_prefix = discord.ui.TextInput(label="Ticket Channel Prefix (e.g. verification)", max_length=30, required=True)

    def __init__(self, panel_key: str, panel: dict):
        super().__init__()
        self.panel_key = panel_key
        self.panel_title.default = panel.get("panel_title", "🎫 Support & Verification")
        self.panel_desc.default = panel.get("panel_desc", "Click the button below to open a private ticket.")
        self.button_label.default = panel.get("button_label", "🎫 Open Ticket")
        self.channel_prefix.default = panel.get("category", "ticket")

    async def on_submit(self, interaction: discord.Interaction):
        cfg = get_guild_config(interaction.guild.id)
        panel = cfg.get("tickets", {}).get(self.panel_key)
        if not panel:
            await interaction.response.send_message("⚠️ Panel not found.", ephemeral=True)
            return

        panel["panel_title"] = self.panel_title.value.strip()
        panel["panel_desc"] = self.panel_desc.value.strip()
        panel["button_label"] = self.button_label.value.strip()
        panel["category"] = self.channel_prefix.value.strip()
        update_guild_config(interaction.guild.id, cfg)

        await _refresh_panel_message(interaction.guild, self.panel_key, panel, include_edit_btn=True)
        await interaction.response.send_message("✅ Public panel title, message, button & ticket name updated!", ephemeral=True)


class EditInsideTicketModal(discord.ui.Modal, title="💬 Edit Inside-Ticket Title & Text"):
    inside_title = discord.ui.TextInput(label="Inside-Ticket Embed Title", max_length=100, required=True)
    welcome_msg = discord.ui.TextInput(
        label="Inside-Ticket Message (use {user})",
        style=discord.TextStyle.paragraph,
        max_length=1000,
        required=True
    )

    def __init__(self, panel_key: str, panel: dict):
        super().__init__()
        self.panel_key = panel_key
        self.inside_title.default = panel.get("inside_title", "🎫 Verification Ticket")
        self.welcome_msg.default = panel.get("welcome_msg", "Welcome {user}! Please introduce yourself so staff can verify you.")

    async def on_submit(self, interaction: discord.Interaction):
        cfg = get_guild_config(interaction.guild.id)
        panel = cfg.get("tickets", {}).get(self.panel_key)
        if not panel:
            await interaction.response.send_message("⚠️ Panel not found.", ephemeral=True)
            return

        panel["inside_title"] = self.inside_title.value.strip()
        panel["welcome_msg"] = self.welcome_msg.value.strip()
        update_guild_config(interaction.guild.id, cfg)
        await interaction.response.send_message("✅ Inside-ticket title & text updated!", ephemeral=True)


# --- ROLE SELECTORS ---
class OpenAllowedRolesView(discord.ui.View):
    def __init__(self, panel_key: str):
        super().__init__(timeout=60)
        self.panel_key = panel_key

    @discord.ui.select(cls=discord.ui.RoleSelect, placeholder="Select roles allowed to OPEN tickets (e.g. Applicant)", min_values=0, max_values=5)
    async def select_openers(self, interaction: discord.Interaction, select: discord.ui.RoleSelect):
        cfg = get_guild_config(interaction.guild.id)
        panel = cfg.get("tickets", {}).get(self.panel_key)
        if not panel:
            await interaction.response.edit_message(content="⚠️ Panel not found.", view=None)
            return

        rids = [r.id for r in select.values]
        panel["open_role_ids"] = rids
        update_guild_config(interaction.guild.id, cfg)

        names = ", ".join(r.name for r in select.values) if select.values else "Everyone"
        await interaction.response.edit_message(content=f"✅ Only **{names}** can now open tickets from this panel.", view=None)


class StaffRolesSelectView(discord.ui.View):
    def __init__(self, panel_key: str):
        super().__init__(timeout=60)
        self.panel_key = panel_key

    @discord.ui.select(cls=discord.ui.RoleSelect, placeholder="Select Staff roles allowed to VIEW & APPROVE tickets", min_values=1, max_values=5)
    async def select_staff(self, interaction: discord.Interaction, select: discord.ui.RoleSelect):
        cfg = get_guild_config(interaction.guild.id)
        panel = cfg.get("tickets", {}).get(self.panel_key)
        if not panel:
            await interaction.response.edit_message(content="⚠️ Panel not found.", view=None)
            return

        rids = [r.id for r in select.values]
        panel["access_role_ids"] = rids
        panel["mention_role_ids"] = rids
        panel["action_role_ids"] = rids
        update_guild_config(interaction.guild.id, cfg)

        names = ", ".join(r.name for r in select.values)
        await interaction.response.edit_message(content=f"✅ Staff & Approver roles set to: **{names}**", view=None)


class RoleSwapSelectView(discord.ui.View):
    def __init__(self, panel_key: str):
        super().__init__(timeout=60)
        self.panel_key = panel_key

    @discord.ui.select(cls=discord.ui.RoleSelect, placeholder="1. Role to GIVE on Approve (e.g. Camper)", min_values=0, max_values=1, row=0)
    async def select_give(self, interaction: discord.Interaction, select: discord.ui.RoleSelect):
        cfg = get_guild_config(interaction.guild.id)
        panel = cfg.get("tickets", {}).get(self.panel_key)
        if panel:
            panel["give_role_id"] = select.values[0].id if select.values else None
            update_guild_config(interaction.guild.id, cfg)
            await _refresh_panel_message(interaction.guild, self.panel_key, panel, include_edit_btn=True)
        await interaction.response.send_message(
            f"✅ Give Role set to: **{select.values[0].name if select.values else 'None'}**",
            ephemeral=True
        )

    @discord.ui.select(cls=discord.ui.RoleSelect, placeholder="2. Role to REMOVE on Approve (e.g. Applicant)", min_values=0, max_values=1, row=1)
    async def select_remove(self, interaction: discord.Interaction, select: discord.ui.RoleSelect):
        cfg = get_guild_config(interaction.guild.id)
        panel = cfg.get("tickets", {}).get(self.panel_key)
        if panel:
            panel["remove_role_id"] = select.values[0].id if select.values else None
            update_guild_config(interaction.guild.id, cfg)
            await _refresh_panel_message(interaction.guild, self.panel_key, panel, include_edit_btn=True)
        await interaction.response.send_message(
            f"✅ Remove Role set to: **{select.values[0].name if select.values else 'None'}**",
            ephemeral=True
        )


class PanelEditorMenuView(discord.ui.View):
    def __init__(self, panel_key: str):
        super().__init__(timeout=120)
        self.panel_key = panel_key

    @discord.ui.button(label="📝 Public Panel & Name", style=discord.ButtonStyle.primary, row=0)
    async def edit_public(self, interaction: discord.Interaction, button: discord.ui.Button):
        cfg = get_guild_config(interaction.guild.id)
        panel = cfg.get("tickets", {}).get(self.panel_key)
        if not panel:
            await interaction.response.send_message("⚠️ Panel not found.", ephemeral=True)
            return
        await interaction.response.send_modal(EditPublicPanelModal(self.panel_key, panel))

    @discord.ui.button(label="💬 Inside-Ticket Title & Text", style=discord.ButtonStyle.primary, row=0)
    async def edit_inside(self, interaction: discord.Interaction, button: discord.ui.Button):
        cfg = get_guild_config(interaction.guild.id)
        panel = cfg.get("tickets", {}).get(self.panel_key)
        if not panel:
            await interaction.response.send_message("⚠️ Panel not found.", ephemeral=True)
            return
        await interaction.response.send_modal(EditInsideTicketModal(self.panel_key, panel))

    @discord.ui.button(label="🎫 Who Can Open", style=discord.ButtonStyle.secondary, row=1)
    async def edit_openers(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message(
            "Select which role(s) are allowed to click and **OPEN** this ticket (e.g. `@Applicant`):",
            view=OpenAllowedRolesView(self.panel_key),
            ephemeral=True
        )

    @discord.ui.button(label="👀 Staff & Approver Roles", style=discord.ButtonStyle.secondary, row=1)
    async def edit_staff(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message(
            "Select which role(s) can **VIEW & APPROVE/CLOSE** these tickets:",
            view=StaffRolesSelectView(self.panel_key),
            ephemeral=True
        )

    @discord.ui.button(label="🎭 Role Swap (Approve)", style=discord.ButtonStyle.secondary, row=2)
    async def edit_roleswap(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message(
            "Optional: Choose roles to **Give** and **Remove** when Staff clicks **✅ Approve**:",
            view=RoleSwapSelectView(self.panel_key),
            ephemeral=True
        )

    @discord.ui.button(label="✅ Done (Hide Edit Button)", style=discord.ButtonStyle.success, row=2)
    async def finish_edit(self, interaction: discord.Interaction, button: discord.ui.Button):
        cfg = get_guild_config(interaction.guild.id)
        panel = cfg.get("tickets", {}).get(self.panel_key)
        if panel:
            await _refresh_panel_message(interaction.guild, self.panel_key, panel, include_edit_btn=False)
        await interaction.response.edit_message(content="🎉 Ticket panel published! (Use `?editticket` anytime to edit again).", view=None)


# --- MAIN TICKET COG ---
class TicketSystemCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel: discord.abc.GuildChannel):
        if not isinstance(channel, discord.TextChannel):
            return
        cfg = get_guild_config(channel.guild.id)
        if str(channel.id) in cfg.get("active_tickets", {}):
            del cfg["active_tickets"][str(channel.id)]
            update_guild_config(channel.guild.id, cfg)

    @commands.Cog.listener()
    async def on_interaction(self, interaction: discord.Interaction):
        if interaction.type != discord.InteractionType.component:
            return
        cid = interaction.data.get("custom_id", "")

        if cid.startswith("ember_tkt_edit:"):
            panel_key = cid.split(":", 1)[1]
            cfg = get_guild_config(interaction.guild.id)
            panel = cfg.get("tickets", {}).get(panel_key)
            if not panel or not _can_edit_ticket_panel(interaction.user, interaction.guild, panel):
                await interaction.response.send_message("🔒 Only the panel creator, Owner, or `?wlticket` users can edit this panel.", ephemeral=True)
                return
            await interaction.response.send_message(
                f"⚙️ **Ticket Panel Editor (`{panel.get('category', 'Ticket')}`):**",
                view=PanelEditorMenuView(panel_key),
                ephemeral=True
            )

        elif cid.startswith("ember_tkt_open:"):
            panel_key = cid.split(":", 1)[1]
            await self._handle_open_ticket(interaction, panel_key)

        elif cid.startswith("ember_tkt_act:"):
            _, action_type = cid.split(":", 1)
            await self._handle_ticket_action(interaction, action_type)

    async def _handle_open_ticket(self, interaction: discord.Interaction, panel_key: str):
        guild = interaction.guild
        user = interaction.user
        cfg = get_guild_config(guild.id)
        panel = cfg.get("tickets", {}).get(panel_key)

        if not panel:
            await interaction.response.send_message("⚠️ This ticket panel is no longer active.", ephemeral=True)
            return

        # Check selective opener roles (e.g., only @Applicant can open)
        allowed_openers = panel.get("open_role_ids", [])
        if allowed_openers:
            user_rids = {r.id for r in user.roles}
            if not any(rid in user_rids for rid in allowed_openers):
                await interaction.response.send_message("🔒 You do not have the required role to open this ticket.", ephemeral=True)
                return

        await interaction.response.defer(ephemeral=True)

        for ch_id_str, tdata in list(cfg.get("active_tickets", {}).items()):
            if tdata.get("user_id") == user.id and tdata.get("panel_key") == panel_key:
                existing = guild.get_channel(int(ch_id_str))
                if existing:
                    await interaction.followup.send(f"⚠️ You already have an open ticket: {existing.mention}", ephemeral=True)
                    return
                del cfg["active_tickets"][ch_id_str]

        access_role_ids = panel.get("access_role_ids", [])
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(
                view_channel=False,
                create_public_threads=False,
                create_private_threads=False,
                send_messages_in_threads=False
            ),
            user: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                create_public_threads=False,
                create_private_threads=False,
                send_messages_in_threads=False
            ),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True)
        }
        for rid in access_role_ids:
            role = guild.get_role(rid)
            if role:
                overwrites[role] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)
        for role in guild.roles:
            if role.permissions.administrator:
                overwrites[role] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)

        cat_slug = "".join(c for c in panel.get("category", "ticket").lower() if c.isalnum())[:15] or "ticket"
        safe_name = f"{cat_slug}-{user.name.lower()[:12]}"
        ticket_ch = await guild.create_text_channel(
            name=safe_name,
            category=interaction.channel.category,
            overwrites=overwrites,
            topic=f"[{panel.get('category', 'Ticket')}] Ticket for {user} ({user.id})"
        )

        opened_at = datetime.now().strftime("%Y-%m-%d %H:%M")
        cfg["active_tickets"][str(ticket_ch.id)] = {
            "user_id": user.id,
            "panel_key": panel_key,
            "category": panel.get("category", "Ticket"),
            "opened_at": opened_at,
            "action_role_ids": panel.get("action_role_ids", []),
            "give_role_id": panel.get("give_role_id"),
            "remove_role_id": panel.get("remove_role_id")
        }

        hist_list = cfg.setdefault("ticket_history", {}).setdefault(str(user.id), [])
        hist_list.append({
            "channel": ticket_ch.name,
            "category": panel.get("category", "Ticket"),
            "button": panel.get("button_label", "Open Ticket"),
            "opened_at": opened_at,
            "status": "Open",
            "handled_by": "—"
        })
        update_guild_config(guild.id, cfg)

        view = discord.ui.View(timeout=None)
        if panel.get("give_role_id") or panel.get("remove_role_id"):
            view.add_item(discord.ui.Button(label="✅ Approve & Verify", style=discord.ButtonStyle.success, custom_id="ember_tkt_act:approve"))
        view.add_item(discord.ui.Button(label="🔒 Close Ticket", style=discord.ButtonStyle.danger, custom_id="ember_tkt_act:close"))

        inside_title = panel.get("inside_title") or f"🎫 {panel.get('category', 'Ticket')}"
        welcome_txt = panel.get("welcome_msg", "Hello {user}!").replace("{user}", user.mention)
        embed = discord.Embed(
            title=inside_title,
            description=welcome_txt,
            color=discord.Color.orange()
        )
        mention_roles = " ".join(f"<@&{rid}>" for rid in panel.get("mention_role_ids", []))
        content_ping = f"{user.mention} {mention_roles}".strip()

        await ticket_ch.send(content=content_ping, embed=embed, view=view)
        log_event(guild.name, "TICKET-OPEN", f"[{panel.get('category', 'Ticket')}] Opened #{ticket_ch.name} for {user}", guild.id)
        await interaction.followup.send(f"✅ Ticket created: {ticket_ch.mention}", ephemeral=True)

    async def _handle_ticket_action(self, interaction: discord.Interaction, action_type: str):
        guild = interaction.guild
        cfg = get_guild_config(guild.id)
        tdata = cfg.get("active_tickets", {}).get(str(interaction.channel.id))

        if not tdata:
            await interaction.response.send_message("⚠️ Ticket record not found.", ephemeral=True)
            return

        target_uid = tdata.get("user_id")

        # Prevent ticket opener from approving their own ticket
        if action_type == "approve" and interaction.user.id == target_uid:
            await interaction.response.send_message("❌ You cannot approve your own ticket.", ephemeral=True)
            return

        allowed_rids = tdata.get("action_role_ids", [])
        user_rids = {r.id for r in interaction.user.roles}
        can_click = (
            any(rid in user_rids for rid in allowed_rids)
            if allowed_rids
            else is_owner(interaction.user)
        )

        if not can_click:
            await interaction.response.send_message("🔒 Only selected Staff/Approver roles can handle this ticket.", ephemeral=True)
            return

        await interaction.response.defer()
        member = guild.get_member(target_uid) if target_uid else None

        if action_type == "approve" and member:
            rem_id = tdata.get("remove_role_id")
            give_id = tdata.get("give_role_id")
            try:
                if rem_id:
                    r_rem = guild.get_role(rem_id)
                    if r_rem and r_rem in member.roles:
                        await member.remove_roles(r_rem, reason="Ember Ticket Approved")
                if give_id:
                    r_give = guild.get_role(give_id)
                    if r_give:
                        await member.add_roles(r_give, reason="Ember Ticket Approved")

                ver_vc_id = cfg.get("verification_vc_id")
                if ver_vc_id and member.voice and member.voice.channel and member.voice.channel.id == ver_vc_id:
                    try:
                        await member.move_to(None, reason="Ticket approved")
                    except discord.Forbidden:
                        pass
            except discord.Forbidden:
                await interaction.followup.send("❌ Role hierarchy error! Move Ember's role higher.")
                return

        status_label = "Approved" if action_type == "approve" else "Closed"
        for entry in reversed(cfg.get("ticket_history", {}).get(str(target_uid), [])):
            if entry.get("status") == "Open":
                entry["status"] = status_label
                entry["handled_by"] = str(interaction.user)
                break

        del cfg["active_tickets"][str(interaction.channel.id)]
        update_guild_config(guild.id, cfg)

        log_event(guild.name, f"TICKET-{status_label.upper()}", f"#{interaction.channel.name} {status_label} by {interaction.user}", guild.id)
        await interaction.followup.send(f"✅ Ticket **{status_label}**. Closing in 4 seconds...")
        await asyncio.sleep(4)
        try:
            await interaction.channel.delete(reason=f"Ticket {status_label}")
        except discord.NotFound:
            pass

    # --- DEPLOY DUMMY TICKET PANEL (?setticket [#channel]) ---
    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="setticket", description="Deploy an editable ticket panel in the current or chosen channel")
    async def set_ticket_dummy(self, ctx: commands.Context, channel: discord.TextChannel | None = None):
        if ctx.guild is None or not isinstance(ctx.author, discord.Member):
            return

        cfg = get_guild_config(ctx.guild.id)
        allowed_roles = cfg.get("cmd_whitelist", {}).get("setticket", [])
        user_rids = {r.id for r in ctx.author.roles}
        can_create = (
            is_owner(ctx.author)
            or ctx.author.id in cfg.get("ticket_editors", [])
            or any(rid in user_rids for rid in allowed_roles)
        )
        if not can_create:
            return

        target_ch = channel or ctx.channel
        panel_key = f"tkt_{target_ch.id}_{int(time.time())}"

        panel_data = {
            "creator_id": ctx.author.id,
            "channel_id": target_ch.id,
            "msg_id": 0,
            "category": "verification",
            "button_label": "🎫 Open Ticket",
            "panel_title": "🎫 Support & Verification",
            "panel_desc": "Click the button below to open a private ticket with our team.",
            "inside_title": "🎫 Verification Ticket",
            "welcome_msg": "Hello {user}! Please introduce yourself so staff can assist you.",
            "open_role_ids": [],
            "access_role_ids": [],
            "mention_role_ids": [],
            "action_role_ids": [],
            "give_role_id": None,
            "remove_role_id": None
        }

        embed = discord.Embed(
            title=panel_data["panel_title"],
            description=panel_data["panel_desc"],
            color=discord.Color.orange()
        )
        view = discord.ui.View(timeout=None)
        view.add_item(discord.ui.Button(label=panel_data["button_label"], style=discord.ButtonStyle.primary, custom_id=f"ember_tkt_open:{panel_key}"))
        view.add_item(discord.ui.Button(label="⚙️ Edit Panel", style=discord.ButtonStyle.secondary, custom_id=f"ember_tkt_edit:{panel_key}"))

        msg = await target_ch.send(embed=embed, view=view)
        panel_data["msg_id"] = msg.id

        cfg.setdefault("tickets", {})[panel_key] = panel_data
        update_guild_config(ctx.guild.id, cfg)

        log_event(ctx.guild.name, "SETUP", f"Deployed dummy ticket panel in #{target_ch.name} [by {ctx.author}]", ctx.guild.id)
        if target_ch.id != ctx.channel.id:
            await ctx.send(f"✅ Dummy ticket panel deployed in {target_ch.mention}. Click **⚙️ Edit Panel** on it to customize.")
        elif ctx.interaction:
            await ctx.send("✅ Dummy ticket panel created! Click **⚙️ Edit Panel** to customize.", delete_after=6)

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="editticket", description="Re-enable the Edit button on ticket panels in a channel")
    async def edit_ticket_restore(self, ctx: commands.Context, channel: discord.TextChannel | None = None):
        if ctx.guild is None or not isinstance(ctx.author, discord.Member):
            return
        target_ch = channel or ctx.channel
        cfg = get_guild_config(ctx.guild.id)
        restored = 0
        for pkey, pdata in cfg.get("tickets", {}).items():
            if pdata.get("channel_id") == target_ch.id and _can_edit_ticket_panel(ctx.author, ctx.guild, pdata):
                await _refresh_panel_message(ctx.guild, pkey, pdata, include_edit_btn=True)
                restored += 1
        if restored:
            await ctx.send(f"⚙️ Restored Edit button on {restored} panel(s).")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="wlticket", description="[Owner] Whitelist a user to create and edit ticket panels")
    @ember_perm("wlticket", admin_only=True, console_only=False)
    async def wl_ticket_user(self, ctx: commands.Context, member: discord.Member):
        cfg = get_guild_config(ctx.guild.id)
        editors = cfg.setdefault("ticket_editors", [])
        if member.id not in editors:
            editors.append(member.id)
            update_guild_config(ctx.guild.id, cfg)
        log_event(ctx.guild.name, "WL-TICKET", f"Whitelisted {member} for ticket panels [by {ctx.author}]", ctx.guild.id)
        await ctx.send("🛡️ User ticket whitelisted successfully.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="unwlticket", description="[Owner] Remove a user from ticket panel editors")
    @ember_perm("unwlticket", admin_only=True, console_only=False)
    async def unwl_ticket_user(self, ctx: commands.Context, member: discord.Member):
        cfg = get_guild_config(ctx.guild.id)
        editors = cfg.get("ticket_editors", [])
        if member.id in editors:
            editors.remove(member.id)
            update_guild_config(ctx.guild.id, cfg)
        log_event(ctx.guild.name, "UNWL-TICKET", f"Removed {member} from ticket editors [by {ctx.author}]", ctx.guild.id)
        await ctx.send("🗑️ User removed from ticket whitelist.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="tickethistory", description="View ticket history of a member")
    @ember_perm("tickethistory")
    async def ticket_history(self, ctx: commands.Context, member: discord.Member):
        cfg = get_guild_config(ctx.guild.id)
        records = cfg.get("ticket_history", {}).get(str(member.id), [])

        if not records:
            await ctx.send(f"📂 No ticket history found for **{member.name}**.")
            return

        lines = []
        for idx, rec in enumerate(records[-15:], 1):
            lines.append(
                f"`#{idx}` **[{rec['category']}]** `{rec['channel']}` • Opened: `{rec['opened_at']}` • **{rec['status']}** *(by {rec['handled_by']})*"
            )

        embed = discord.Embed(
            title=f"📜 Ticket History — {member.name} (Total: {len(records)})",
            description="\n".join(lines),
            color=discord.Color.orange()
        )
        await ctx.send(embed=embed)

async def setup(bot: commands.Bot):
    await bot.add_cog(TicketSystemCog(bot))
