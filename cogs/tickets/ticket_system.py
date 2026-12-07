import asyncio
import time
from datetime import datetime
import discord
from discord.ext import commands
from core.database import get_guild_config, update_guild_config
from core.checks import ember_perm, is_owner
from core.logger import log_event

# --- INSIDE-TICKET DYNAMIC ACTION HANDLER ---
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

        # 1. PUBLIC PANEL BUTTON CLICK -> OPEN TICKET
        if cid.startswith("ember_tkt_open:"):
            _, panel_key, btn_idx_str = cid.split(":", 2)
            await self._handle_open_ticket(interaction, panel_key, int(btn_idx_str))

        # 2. INSIDE-TICKET ACTION BUTTON CLICK -> APPROVE / CLOSE
        elif cid.startswith("ember_tkt_act:"):
            _, action_type = cid.split(":", 1)
            await self._handle_ticket_action(interaction, action_type)

    async def _handle_open_ticket(self, interaction: discord.Interaction, panel_key: str, btn_idx: int):
        guild = interaction.guild
        user = interaction.user
        cfg = get_guild_config(guild.id)
        panel = cfg.get("tickets", {}).get(panel_key)

        if not panel:
            await interaction.response.send_message("⚠️ This ticket panel is no longer active.", ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True)

        # Prevent duplicate open ticket for same panel
        for ch_id_str, tdata in list(cfg.get("active_tickets", {}).items()):
            if tdata.get("user_id") == user.id and tdata.get("panel_key") == panel_key:
                existing = guild.get_channel(int(ch_id_str))
                if existing:
                    await interaction.followup.send(f"⚠️ You already have an open ticket: {existing.mention}", ephemeral=True)
                    return
                del cfg["active_tickets"][ch_id_str]

        btn_label = panel["panel_buttons"][btn_idx] if btn_idx < len(panel["panel_buttons"]) else "Ticket"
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

        cat_slug = "".join(c for c in panel["category"].lower() if c.isalnum())[:10] or "ticket"
        safe_name = f"{cat_slug}-{user.name.lower()[:12]}"
        ticket_ch = await guild.create_text_channel(
            name=safe_name,
            category=interaction.channel.category,
            overwrites=overwrites,
            topic=f"[{panel['category']}] Ticket for {user} ({user.id})"
        )

        opened_at = datetime.now().strftime("%Y-%m-%d %H:%M")
        cfg["active_tickets"][str(ticket_ch.id)] = {
            "user_id": user.id,
            "panel_key": panel_key,
            "category": panel["category"],
            "button_clicked": btn_label,
            "opened_at": opened_at,
            "action_role_ids": panel.get("action_role_ids", []),
            "give_role_id": panel.get("give_role_id"),
            "remove_role_id": panel.get("remove_role_id")
        }

        # Log into user's ticket history
        hist_list = cfg.setdefault("ticket_history", {}).setdefault(str(user.id), [])
        hist_list.append({
            "channel": ticket_ch.name,
            "category": panel["category"],
            "button": btn_label,
            "opened_at": opened_at,
            "status": "Open",
            "handled_by": "—"
        })
        update_guild_config(guild.id, cfg)

        # Build inside-ticket action buttons
        view = discord.ui.View(timeout=None)
        for act_btn in panel.get("inside_buttons", ["✅ Approve", "🔒 Close"]):
            is_approve = any(k in act_btn.lower() for k in ("approve", "accept", "verify", "✅"))
            style = discord.ButtonStyle.success if is_approve else discord.ButtonStyle.danger
            act_code = "approve" if is_approve else "close"
            view.add_item(discord.ui.Button(label=act_btn[:80], style=style, custom_id=f"ember_tkt_act:{act_code}"))

        welcome_txt = panel.get("welcome_msg", "Hello {user}!").replace("{user}", user.mention)
        embed = discord.Embed(
            title=f"🎫 {panel['category']} — {btn_label}",
            description=welcome_txt,
            color=discord.Color.orange()
        )
        mention_roles = " ".join(f"<@&{rid}>" for rid in panel.get("mention_role_ids", []))
        content_ping = f"{user.mention} {mention_roles}".strip()

        await ticket_ch.send(content=content_ping, embed=embed, view=view)
        log_event(guild.name, "TICKET-OPEN", f"[{panel['category']}] Opened #{ticket_ch.name} for {user} ({btn_label})", guild.id)
        await interaction.followup.send(f"✅ Ticket created: {ticket_ch.mention}", ephemeral=True)

    async def _handle_ticket_action(self, interaction: discord.Interaction, action_type: str):
        guild = interaction.guild
        cfg = get_guild_config(guild.id)
        tdata = cfg.get("active_tickets", {}).get(str(interaction.channel.id))

        if not tdata:
            await interaction.response.send_message("⚠️ Ticket record not found.", ephemeral=True)
            return

        allowed_rids = tdata.get("action_role_ids", [])
        user_rids = {r.id for r in interaction.user.roles}
        can_click = is_owner(interaction.user) or any(rid in user_rids for rid in allowed_rids)

        if not can_click:
            await interaction.response.send_message("🔒 You do not have permission to click ticket action buttons.", ephemeral=True)
            return

        await interaction.response.defer()
        target_uid = tdata.get("user_id")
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

        # Update ticket history record
        status_label = "Approved" if action_type == "approve" else "Closed"
        for entry in reversed(cfg.get("ticket_history", {}).get(str(target_uid), [])):
            if entry.get("status") == "Open":
                entry["status"] = status_label
                entry["handled_by"] = str(interaction.user)
                break

        del cfg["active_tickets"][str(interaction.channel.id)]
        update_guild_config(guild.id, cfg)

        log_event(guild.name, f"TICKET-{status_label.upper()}", f"#{interaction.channel.name} {status_label} by {interaction.user}", guild.id)
        await interaction.followup.send(f"✅ Ticket **{status_label}** by {interaction.user.mention}. Closing in 4 seconds...")
        await asyncio.sleep(4)
        try:
            await interaction.channel.delete(reason=f"Ticket {status_label}")
        except discord.NotFound:
            pass

    # --- INTERACTIVE STEP-BY-STEP ?setticket WIZARD ---
    @commands.hybrid_command(name="setticket")
    @ember_perm("setticket", console_only=True)
    async def set_ticket_wizard(self, ctx: commands.Context):
        def check(m: discord.Message):
            return m.author.id == ctx.author.id and m.channel.id == ctx.channel.id

        async def ask(prompt: str, timeout: float = 90.0) -> discord.Message | None:
            await ctx.send(prompt)
            try:
                msg = await self.bot.wait_for("message", timeout=timeout, check=check)
                if msg.content.strip().lower() == "cancel":
                    await ctx.send("❌ Ticket setup cancelled.")
                    return None
                return msg
            except asyncio.TimeoutError:
                await ctx.send("⏳ Ticket setup timed out.")
                return None

        # Step 1: Category / Type
        m1 = await ask("🎫 **Step 1/7 — Ticket Category:** Enter a name for this ticket type (e.g. `Verification`, `Raise Help`, `Staff Apply`) or type `cancel`:")
        if not m1:
            return
        category_name = m1.content.strip()

        # Step 2: Target Panel Channel
        m2 = await ask("📺 **Step 2/7 — Panel Channel:** Mention the `#channel` where the public ticket button(s) should be posted:")
        if not m2 or not m2.channel_mentions:
            await ctx.send("❌ No valid `#channel` mentioned. Setup cancelled.")
            return
        panel_channel = m2.channel_mentions[0]

        # Step 3: Roles who can SEE the ticket
        m3 = await ask("👀 **Step 3/7 — Ticket View Roles:** Mention all `@roles` who can view and reply inside the ticket (e.g. `@Staff @Mod`):")
        if not m3:
            return
        access_role_ids = [r.id for r in m3.role_mentions]

        # Step 4: Public Panel Embed Title & Message
        m4 = await ask("📝 **Step 4/7 — Public Panel Message:** Write the public message as `Title | Description` (e.g. `🏕️ Campfire Verification | Click below to verify yourself!`):")
        if not m4:
            return
        parts = [p.strip() for p in m4.content.split("|", 1)]
        panel_title = parts[0]
        panel_desc = parts[1] if len(parts) > 1 else parts[0]

        # Step 5: Public Panel Buttons (comma separated)
        m5 = await ask("🔘 **Step 5/7 — Public Buttons (1 to 5):** Write button labels separated by commas `,` (e.g. `👋 Say Hi to Verify, 📩 Need Help`):")
        if not m5:
            return
        panel_buttons = [b.strip() for b in m5.content.split(",") if b.strip()][:5]
        if not panel_buttons:
            panel_buttons = ["🎫 Open Ticket"]

        # Step 6: Inside-Ticket Welcome Message & Ping Roles
        m6 = await ask("💬 **Step 6/7 — Inside-Ticket Message & Mentions:** Write the welcome message inside the ticket (`{user}` supported) and mention any `@roles` to ping (e.g. `Welcome {user}! @Staff will assist you.`):")
        if not m6:
            return
        welcome_msg = m6.content.strip()
        mention_role_ids = [r.id for r in m6.role_mentions]

        # Step 7: Inside-Ticket Buttons, Clicker Roles & Optional Role Swap
        m7 = await ask(
            "⚙️ **Step 7/7 — Inside Buttons, Approver Roles & Optional Role Swap:**\n"
            "Send in format: `Button1, Button2 | @ApproverRole | @GiveRole (optional) | @RemoveRole (optional)`\n"
            "• Example (Verification): `✅ Approve, 🔒 Close | @Staff | @Camper | @Applicant`\n"
            "• Example (Normal Help): `🔒 Close | @Helper`"
        )
        if not m7:
            return

        s7_parts = [p.strip() for p in m7.content.split("|")]
        inside_buttons = [b.strip() for b in s7_parts[0].split(",") if b.strip()][:5] or ["✅ Approve", "🔒 Close"]
        action_role_ids = [r.id for r in m7.role_mentions] if m7.role_mentions else access_role_ids

        # Parse optional give_role and remove_role from segments 2 and 3
        give_role_id = None
        remove_role_id = None
        if len(s7_parts) > 2:
            for r in ctx.guild.roles:
                if f"<@&{r.id}>" in s7_parts[2]:
                    give_role_id = r.id
                    break
        if len(s7_parts) > 3:
            for r in ctx.guild.roles:
                if f"<@&{r.id}>" in s7_parts[3]:
                    remove_role_id = r.id
                    break

        # Deploy Panel
        panel_key = f"tkt_{panel_channel.id}_{int(time.time())}"
        view = discord.ui.View(timeout=None)
        for idx, lbl in enumerate(panel_buttons):
            view.add_item(
                discord.ui.Button(
                    label=lbl[:80],
                    style=discord.ButtonStyle.primary,
                    custom_id=f"ember_tkt_open:{panel_key}:{idx}"
                )
            )

        embed = discord.Embed(title=panel_title, description=panel_desc, color=discord.Color.orange())
        msg = await panel_channel.send(embed=embed, view=view)

        cfg = get_guild_config(ctx.guild.id)
        cfg.setdefault("tickets", {})[panel_key] = {
            "category": category_name,
            "channel_id": panel_channel.id,
            "msg_id": msg.id,
            "access_role_ids": access_role_ids,
            "mention_role_ids": mention_role_ids,
            "action_role_ids": action_role_ids,
            "panel_title": panel_title,
            "panel_desc": panel_desc,
            "panel_buttons": panel_buttons,
            "welcome_msg": welcome_msg,
            "inside_buttons": inside_buttons,
            "give_role_id": give_role_id,
            "remove_role_id": remove_role_id
        }
        update_guild_config(ctx.guild.id, cfg)

        log_event(ctx.guild.name, "SETUP", f"Deployed '{category_name}' ticket panel in #{panel_channel.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🎉 **{category_name}** ticket panel deployed in {panel_channel.mention} with `{len(panel_buttons)}` button(s)!")

    @commands.hybrid_command(name="tickethistory")
    @ember_perm("tickethistory")
    async def ticket_history(self, ctx: commands.Context, member: discord.Member):
        cfg = get_guild_config(ctx.guild.id)
        records = cfg.get("ticket_history", {}).get(str(member.id), [])

        if not records:
            await ctx.send(f"📂 No ticket history found for {member.mention}.")
            return

        lines = []
        for idx, rec in enumerate(records[-15:], 1):
            lines.append(
                f"`#{idx}` **[{rec['category']}]** `{rec['channel']}` • Button: *{rec['button']}*\n"
                f"   ↳ Opened: `{rec['opened_at']}` | Status: **{rec['status']}** | By: `{rec['handled_by']}`"
            )

        embed = discord.Embed(
            title=f"📜 Ticket History — {member.display_name} (Total: {len(records)})",
            description="\n".join(lines),
            color=discord.Color.orange()
        )
        await ctx.send(embed=embed)

async def setup(bot: commands.Bot):
    await bot.add_cog(TicketSystemCog(bot))
