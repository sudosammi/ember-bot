import asyncio
from datetime import timedelta
import discord
from discord.ext import commands, tasks
from utils import BOT_VERSION, get_guild_config, update_guild_config, log_event

# --- CENTRALIZED PERMISSION & VOICE ENGINE ---
async def apply_channel_rules(guild: discord.Guild, cfg: dict, ctype: str, channel: discord.abc.GuildChannel):
    applicant_role = guild.get_role(cfg["roles"]["applicant"]) if cfg["roles"].get("applicant") else None
    verified_role = guild.get_role(cfg["roles"]["verified"]) if cfg["roles"].get("verified") else None
    bot_role = guild.get_role(cfg["roles"]["bot"]) if cfg["roles"].get("bot") else None
    everyone = guild.default_role

    if ctype == "verification":
        await channel.set_permissions(
            everyone,
            view_channel=False,
            send_messages=False,
            create_public_threads=False,
            create_private_threads=False,
            send_messages_in_threads=False
        )
        if applicant_role:
            await channel.set_permissions(
                applicant_role,
                view_channel=True,
                send_messages=False,
                read_message_history=True,
                create_public_threads=False,
                create_private_threads=False,
                send_messages_in_threads=False
            )
        if verified_role:
            await channel.set_permissions(verified_role, view_channel=False)

    elif ctype == "verification_vc":
        await channel.set_permissions(everyone, view_channel=False, connect=False, speak=False)
        if applicant_role:
            await channel.set_permissions(applicant_role, view_channel=True, connect=True, speak=True)
        if verified_role:
            await channel.set_permissions(verified_role, view_channel=False, connect=False, speak=False)
        await channel.set_permissions(guild.me, view_channel=True, connect=True, speak=True, deafen_members=True)
        for uid in cfg.get("vc_managers", []):
            member = guild.get_member(int(uid))
            if member:
                await channel.set_permissions(member, view_channel=True, connect=True, speak=True, mute_members=True, move_members=True)

    elif ctype == "general":
        await channel.set_permissions(everyone, view_channel=False)
        if applicant_role:
            await channel.set_permissions(applicant_role, view_channel=False)
        if verified_role:
            await channel.set_permissions(verified_role, view_channel=True, send_messages=True, read_message_history=True)

    elif ctype == "only_media":
        await channel.set_permissions(everyone, view_channel=False)
        if verified_role:
            await channel.set_permissions(verified_role, view_channel=True, send_messages=True, attach_files=True, embed_links=True)

    elif ctype == "music_vc":
        await channel.set_permissions(everyone, view_channel=False, connect=False, speak=False)
        if verified_role:
            await channel.set_permissions(verified_role, view_channel=True, connect=True, speak=False, use_voice_activation=False)
        if bot_role:
            await channel.set_permissions(bot_role, view_channel=True, connect=True, speak=True)
        for member in guild.members:
            if member.bot:
                await channel.set_permissions(member, view_channel=True, connect=True, speak=True)

    elif ctype == "intro":
        await channel.set_permissions(
            everyone,
            view_channel=False,
            send_messages=False,
            create_public_threads=False,
            create_private_threads=False,
            send_messages_in_threads=False
        )
        if verified_role:
            await channel.set_permissions(
                verified_role,
                view_channel=True,
                send_messages=False,
                read_message_history=True,
                create_public_threads=False,
                create_private_threads=False,
                send_messages_in_threads=False
            )

    elif ctype == "information":
        await channel.set_permissions(
            everyone,
            view_channel=False,
            send_messages=False,
            create_public_threads=False,
            create_private_threads=False,
            send_messages_in_threads=False
        )
        if verified_role:
            await channel.set_permissions(
                verified_role,
                view_channel=True,
                send_messages=False,
                add_reactions=True,
                read_message_history=True,
                create_public_threads=False,
                create_private_threads=False,
                send_messages_in_threads=False
            )

    elif ctype == "rules":
        await channel.set_permissions(
            everyone,
            view_channel=True,
            send_messages=False,
            read_message_history=True,
            create_public_threads=False,
            create_private_threads=False,
            send_messages_in_threads=False
        )


def build_dashboard_embed(guild: discord.Guild, cfg: dict) -> discord.Embed:
    try:
        import nacl
        voice_lib = "✅ PyNaCl Active"
    except ImportError:
        voice_lib = "❌ PyNaCl Missing"

    ver_vc_id = cfg["channels"].get("verification_vc")
    if ver_vc_id:
        if guild.voice_client and guild.voice_client.is_connected() and guild.voice_client.channel.id == ver_vc_id:
            vc_status = f"🟢 Deafened in <#{ver_vc_id}>"
        else:
            vc_status = f"🟡 Connecting to <#{ver_vc_id}>..."
    else:
        vc_status = "⚪ Not Selected"

    r = cfg["roles"]
    roles_txt = (
        f"• **Applicant:** {'<@&' + str(r['applicant']) + '>' if r.get('applicant') else '❌ Unset'}\n"
        f"• **Verified:** {'<@&' + str(r['verified']) + '>' if r.get('verified') else '❌ Unset'}\n"
        f"• **Bot Role:** {'<@&' + str(r['bot']) + '>' if r.get('bot') else '❌ Unset'}"
    )

    ch = cfg["channels"]
    channels_txt = (
        f"• **Verification:** {'<#' + str(ch['verification']) + '>' if ch.get('verification') else '—'}\n"
        f"• **Verification VC:** {'<#' + str(ch['verification_vc']) + '>' if ch.get('verification_vc') else '—'}\n"
        f"• **Music VC:** {'<#' + str(ch['music_vc']) + '>' if ch.get('music_vc') else '—'}\n"
        f"• **General:** {'<#' + str(ch['general']) + '>' if ch.get('general') else '—'}\n"
        f"• **Only Media:** {'<#' + str(ch['only_media']) + '>' if ch.get('only_media') else '—'}\n"
        f"• **Intro:** {'<#' + str(ch['intro']) + '>' if ch.get('intro') else '—'}\n"
        f"• **Information:** {'<#' + str(ch['information']) + '>' if ch.get('information') else '—'}\n"
        f"• **Rules:** {'<#' + str(ch['rules']) + '>' if ch.get('rules') else '—'}"
    )

    managers = cfg.get("vc_managers", [])
    mgr_txt = ", ".join(f"<@{uid}>" for uid in managers) if managers else "None added"

    embed = discord.Embed(
        title=f"🔥 Ember {BOT_VERSION} — Interactive Control Center",
        description=(
            "Configure your entire server without typing commands! Pick a slot from the dropdowns below, "
            "or use the action buttons at the bottom.\n\n"
            f"**Voice Engine:** {voice_lib} | **Verification VC:** {vc_status}\n"
            f"**VC Managers:** {mgr_txt} | **Open Tickets:** `{len(cfg['active_tickets'])}`"
        ),
        color=discord.Color.orange()
    )
    embed.add_field(name="🎭 Bound Roles", value=roles_txt, inline=True)
    embed.add_field(name="📺 Bound Channels", value=channels_txt, inline=True)
    embed.set_footer(text="Commands: .setupember (Init) | .emberupgrade (Upgrade & Patch)")
    return embed


# --- INTERACTIVE ROLE PICKER VIEW ---
class RoleBindView(discord.ui.View):
    def __init__(self, slot: str, label: str, setup_cog):
        super().__init__(timeout=60)
        self.slot = slot
        self.label = label
        self.setup_cog = setup_cog

    @discord.ui.select(cls=discord.ui.RoleSelect, placeholder="Select target Discord Role...", min_values=1, max_values=1)
    async def role_selected(self, interaction: discord.Interaction, select: discord.ui.RoleSelect):
        role = select.values[0]
        guild = interaction.guild
        cfg = get_guild_config(guild.id)
        cfg["roles"][self.slot] = role.id
        update_guild_config(guild.id, cfg)

        extra_note = ""
        if self.slot == "bot":
            synced = 0
            for m in guild.members:
                if m.bot and role not in m.roles:
                    try:
                        await m.add_roles(role, reason="Ember GUI Bot Role Sync")
                        synced += 1
                    except discord.Forbidden:
                        pass
            music_vc_id = cfg["channels"].get("music_vc")
            if music_vc_id:
                music_vc = guild.get_channel(music_vc_id)
                if music_vc:
                    await apply_channel_rules(guild, cfg, "music_vc", music_vc)
            extra_note = f" (Synced `{synced}` bot(s) & updated Music VC)"

        log_event(guild.name, "GUI-SETUP", f"Bound {self.label} -> @{role.name}{extra_note}", guild.id)
        await self.setup_cog.refresh_dashboard(guild)
        await interaction.response.edit_message(content=f"✅ Bound **{self.label}** to {role.mention}{extra_note}!", view=None)


# --- INTERACTIVE CHANNEL PICKER VIEW ---
class ChannelBindView(discord.ui.View):
    def __init__(self, ctype: str, label: str, setup_cog):
        super().__init__(timeout=60)
        self.ctype = ctype
        self.label = label
        self.setup_cog = setup_cog

        vc_only = ctype in ("verification_vc", "music_vc")
        ch_types = [discord.ChannelType.voice] if vc_only else [discord.ChannelType.text]

        picker = discord.ui.ChannelSelect(
            placeholder=f"Select {'Voice' if vc_only else 'Text'} Channel for {label}...",
            channel_types=ch_types,
            min_values=1,
            max_values=1
        )
        picker.callback = self.channel_selected
        self.add_item(picker)

    async def channel_selected(self, interaction: discord.Interaction):
        selected_meta = interaction.data["values"][0]
        guild = interaction.guild
        channel = guild.get_channel(int(selected_meta))
        if channel is None:
            await interaction.response.edit_message(content="❌ Channel not found.", view=None)
            return

        cfg = get_guild_config(guild.id)
        await apply_channel_rules(guild, cfg, self.ctype, channel)

        if self.ctype == "intro":
            old_sticky_id = cfg.get("intro_sticky_msg_id")
            if old_sticky_id:
                try:
                    old_msg = await channel.fetch_message(old_sticky_id)
                    await old_msg.delete()
                except (discord.NotFound, discord.HTTPException):
                    pass
            sticky_embed = discord.Embed(
                title="📝 Introduce Yourself!",
                description="Click the button below to fill out your aesthetic intro card. Chatting is locked here so everyone's intro stays clean.",
                color=discord.Color.dark_orange()
            )
            msg = await channel.send(embed=sticky_embed, view=IntroButtonView())
            cfg["intro_sticky_msg_id"] = msg.id

        cfg["channels"][self.ctype] = channel.id
        update_guild_config(guild.id, cfg)

        if self.ctype == "verification_vc":
            await self.setup_cog._connect_deafened(guild, channel)

        log_event(guild.name, "GUI-SETUP", f"Configured {self.label} -> #{channel.name}", guild.id)
        await self.setup_cog.refresh_dashboard(guild)
        await interaction.response.edit_message(content=f"✅ Configured **{self.label}** on {channel.mention}!", view=None)


# --- INTERACTIVE VC MANAGER PICKER VIEW ---
class VCManagerSelectView(discord.ui.View):
    def __init__(self, setup_cog):
        super().__init__(timeout=60)
        self.setup_cog = setup_cog

    @discord.ui.select(cls=discord.ui.UserSelect, placeholder="Pick Human or Bot to Add/Remove in Verification VC...", min_values=1, max_values=1)
    async def user_selected(self, interaction: discord.Interaction, select: discord.ui.UserSelect):
        target = select.values[0]
        guild = interaction.guild
        cfg = get_guild_config(guild.id)
        vc_id = cfg["channels"].get("verification_vc")

        if not vc_id:
            await interaction.response.edit_message(content="❌ Configure `Verification VC` first from the Channel dropdown!", view=None)
            return

        vc = guild.get_channel(vc_id)
        if not isinstance(vc, discord.VoiceChannel):
            await interaction.response.edit_message(content="❌ Configured Verification VC no longer exists.", view=None)
            return

        uid_str = str(target.id)
        if uid_str in cfg["vc_managers"]:
            cfg["vc_managers"].remove(uid_str)
            await vc.set_permissions(target, overwrite=None)
            status_msg = f"🗑️ Removed {target.mention} from **Verification VC Managers**."
            log_event(guild.name, "VC-MANAGER", f"Removed {target} from Verification VC managers", guild.id)
        else:
            cfg["vc_managers"].append(uid_str)
            await vc.set_permissions(target, view_channel=True, connect=True, speak=True, mute_members=True, move_members=True)
            status_msg = f"✅ Added {target.mention} as **Verification VC Manager** in {vc.mention}."
            log_event(guild.name, "VC-MANAGER", f"Added {target} to Verification VC managers", guild.id)

        update_guild_config(guild.id, cfg)
        await self.setup_cog.refresh_dashboard(guild)
        await interaction.response.edit_message(content=status_msg, view=None)


# --- MODERATION FORM MODAL ---
class ModerationModal(discord.ui.Modal, title="🔨 Ember Moderation Console"):
    action = discord.ui.TextInput(
        label="Action (mute / unmute / kick / ban / purge)",
        placeholder="e.g. mute",
        max_length=15,
        required=True
    )
    target_id = discord.ui.TextInput(
        label="Target User ID (or Channel ID for purge)",
        placeholder="e.g. 123456789012345678",
        max_length=30,
        required=True
    )
    duration_or_count = discord.ui.TextInput(
        label="Minutes (for mute) OR Msg Count (for purge)",
        placeholder="e.g. 60 (leave blank for kick/ban/unmute)",
        max_length=10,
        required=False
    )
    reason = discord.ui.TextInput(
        label="Reason",
        placeholder="Reason for moderation action...",
        max_length=200,
        required=False
    )

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        guild = interaction.guild
        act = self.action.value.strip().lower()
        reason_txt = self.reason.value.strip() or "No reason provided"

        try:
            tid = int(self.target_id.value.strip())
        except ValueError:
            await interaction.followup.send("❌ Invalid numeric ID.", ephemeral=True)
            return

        if act == "purge":
            ch = guild.get_channel(tid)
            if not isinstance(ch, discord.TextChannel):
                await interaction.followup.send("❌ Text channel not found for that ID.", ephemeral=True)
                return
            amt = int(self.duration_or_count.value.strip()) if self.duration_or_count.value.strip().isdigit() else 10
            amt = max(1, min(amt, 100))
            deleted = await ch.purge(limit=amt)
            log_event(guild.name, "MOD-PURGE", f"Purged {len(deleted)} msgs in #{ch.name} [by {interaction.user}]", guild.id)
            await interaction.followup.send(f"🧹 Deleted **{len(deleted)}** message(s) in {ch.mention}.", ephemeral=True)
            return

        member = guild.get_member(tid)
        if not member:
            await interaction.followup.send("❌ Member not found in this server.", ephemeral=True)
            return
        if member.id == guild.owner_id or member.top_role >= guild.me.top_role:
            await interaction.followup.send("❌ Cannot moderate this member due to role hierarchy.", ephemeral=True)
            return
        if interaction.user.id != guild.owner_id and member.top_role >= interaction.user.top_role:
            await interaction.followup.send("❌ Target member has an equal or higher role than you.", ephemeral=True)
            return

        if act == "mute":
            mins = int(self.duration_or_count.value.strip()) if self.duration_or_count.value.strip().isdigit() else 10
            mins = max(1, min(mins, 10080))
            await member.timeout(timedelta(minutes=mins), reason=f"By {interaction.user}: {reason_txt}")
            log_event(guild.name, "MOD-MUTE", f"Timed out {member} for {mins}m ({reason_txt}) [by {interaction.user}]", guild.id)
            await interaction.followup.send(f"🔇 Muted {member.mention} for **{mins}m**.", ephemeral=True)
        elif act == "unmute":
            await member.timeout(None, reason=f"Unmuted by {interaction.user}")
            log_event(guild.name, "MOD-UNMUTE", f"Unmuted {member} [by {interaction.user}]", guild.id)
            await interaction.followup.send(f"🔊 Unmuted {member.mention}.", ephemeral=True)
        elif act == "kick":
            await member.kick(reason=f"By {interaction.user}: {reason_txt}")
            log_event(guild.name, "MOD-KICK", f"Kicked {member} ({reason_txt}) [by {interaction.user}]", guild.id)
            await interaction.followup.send(f"👢 Kicked **{member}**.", ephemeral=True)
        elif act == "ban":
            await member.ban(reason=f"By {interaction.user}: {reason_txt}")
            log_event(guild.name, "MOD-BAN", f"Banned {member} ({reason_txt}) [by {interaction.user}]", guild.id)
            await interaction.followup.send(f"🔨 Banned **{member}**.", ephemeral=True)
        else:
            await interaction.followup.send("❌ Unknown action. Use `mute`, `unmute`, `kick`, `ban`, or `purge`.", ephemeral=True)


# --- PERSISTENT MASTER CONTROL DASHBOARD VIEW ---
class EmberDashboardView(discord.ui.View):
    def __init__(self, setup_cog=None):
        super().__init__(timeout=None)
        self.setup_cog = setup_cog

    def _get_cog(self, interaction: discord.Interaction):
        return self.setup_cog or interaction.client.get_cog("ServerSetup")

    @discord.ui.select(
        placeholder="🎭 Step 1: Select Role Slot to Configure...",
        custom_id="ember_dash_role_slot",
        row=0,
        options=[
            discord.SelectOption(label="Applicant Role", value="applicant", description="Auto-assigned to humans on join", emoji="🟡"),
            discord.SelectOption(label="Verified Role", value="verified", description="Granted after staff verification", emoji="🟢"),
            discord.SelectOption(label="Bot Role", value="bot", description="Auto-assigned to bots + Music VC speak", emoji="🤖")
        ]
    )
    async def select_role_slot(self, interaction: discord.Interaction, select: discord.ui.Select):
        slot = select.values[0]
        labels = {"applicant": "Applicant Role", "verified": "Verified Role", "bot": "Bot Role"}
        cog = self._get_cog(interaction)
        await interaction.response.send_message(
            f"🎭 Pick the Discord Role for **{labels[slot]}**:",
            view=RoleBindView(slot, labels[slot], cog),
            ephemeral=True
        )

    @discord.ui.select(
        placeholder="📺 Step 2: Select Channel Slot to Configure...",
        custom_id="ember_dash_channel_slot",
        row=1,
        options=[
            discord.SelectOption(label="Verification Channel", value="verification", description="Locked text channel for 'Say Hi' panel", emoji="🪪"),
            discord.SelectOption(label="Verification VC", value="verification_vc", description="24/7 Deafened Ember VC for applicants", emoji="🔊"),
            discord.SelectOption(label="Music VC", value="music_vc", description="Only Bot role speaks, members muted", emoji="🎵"),
            discord.SelectOption(label="General Channel", value="general", description="Verified members main chat", emoji="💬"),
            discord.SelectOption(label="Only Media Channel", value="only_media", description="Auto-deletes text-only messages", emoji="🖼️"),
            discord.SelectOption(label="Intro Channel", value="intro", description="Locked chat + Pop-up Intro Card button", emoji="📝"),
            discord.SelectOption(label="Information Channel", value="information", description="Read-only announcements (threads locked)", emoji="📢"),
            discord.SelectOption(label="Rules Channel", value="rules", description="Read-only rules (threads locked)", emoji="📜")
        ]
    )
    async def select_channel_slot(self, interaction: discord.Interaction, select: discord.ui.Select):
        ctype = select.values[0]
        labels = {
            "verification": "Verification Channel",
            "verification_vc": "Verification VC",
            "music_vc": "Music VC",
            "general": "General Channel",
            "only_media": "Only Media Channel",
            "intro": "Intro Channel",
            "information": "Information Channel",
            "rules": "Rules Channel"
        }
        cog = self._get_cog(interaction)
        await interaction.response.send_message(
            f"📺 Pick the target channel for **{labels[ctype]}**:",
            view=ChannelBindView(ctype, labels[ctype], cog),
            ephemeral=True
        )

    @discord.ui.button(label="👋 Deploy Verify Panel", style=discord.ButtonStyle.success, custom_id="ember_dash_deploy_verify", row=2)
    async def deploy_verify_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        ver_cog = interaction.client.get_cog("VerificationCog")
        if ver_cog:
            await ver_cog.deploy_panel_from_dashboard(interaction)

    @discord.ui.button(label="🎙️ VC Managers", style=discord.ButtonStyle.primary, custom_id="ember_dash_vc_mgr", row=2)
    async def vc_mgr_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        cog = self._get_cog(interaction)
        await interaction.response.send_message(
            "🎙️ Select a human staff or bot to **Add / Toggle** as Verification VC Manager:",
            view=VCManagerSelectView(cog),
            ephemeral=True
        )

    @discord.ui.button(label="🔨 Moderation", style=discord.ButtonStyle.danger, custom_id="ember_dash_mod", row=2)
    async def mod_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(ModerationModal())

    @discord.ui.button(label="🔄 Refresh Status", style=discord.ButtonStyle.secondary, custom_id="ember_dash_refresh", row=2)
    async def refresh_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        cog = self._get_cog(interaction)
        if cog:
            await cog.refresh_dashboard(interaction.guild)
        await interaction.response.send_message("✅ Dashboard & Voice status refreshed!", ephemeral=True)


# --- AESTHETIC INTRO FORM MODAL ---
class IntroModal(discord.ui.Modal, title="🔥 Campfire Intro Card"):
    name_age = discord.ui.TextInput(
        label="Name, Nicknames & Age",
        placeholder="e.g. Sammi | 20 | Sam",
        max_length=100,
        required=True
    )
    country_dms = discord.ui.TextInput(
        label="Country & DMs Status",
        placeholder="e.g. India | Open / Ask First / Closed",
        max_length=100,
        required=True
    )
    likes_dislikes = discord.ui.TextInput(
        label="Likes & Dislikes",
        placeholder="Likes: Coding, Music | Dislikes: Spam",
        style=discord.TextStyle.paragraph,
        max_length=300,
        required=True
    )
    hobbies = discord.ui.TextInput(
        label="Hobbies",
        placeholder="e.g. Gaming, Reading Webnovels, Cybersecurity",
        style=discord.TextStyle.paragraph,
        max_length=250,
        required=True
    )
    extra = discord.ui.TextInput(
        label="Extra (Optional)",
        placeholder="Anything else you want campers to know...",
        style=discord.TextStyle.paragraph,
        max_length=250,
        required=False
    )

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        cfg = get_guild_config(interaction.guild.id)
        intro_channel_id = cfg["channels"].get("intro")
        intro_channel = interaction.guild.get_channel(intro_channel_id) if intro_channel_id else interaction.channel

        na_parts = [p.strip() for p in self.name_age.value.split("|")]
        name_val = na_parts[0] if len(na_parts) > 0 and na_parts[0] else interaction.user.display_name
        age_val = na_parts[1] if len(na_parts) > 1 and na_parts[1] else "—"
        nick_val = na_parts[2] if len(na_parts) > 2 and na_parts[2] else interaction.user.display_name

        cd_parts = [p.strip() for p in self.country_dms.value.split("|")]
        country_val = cd_parts[0] if len(cd_parts) > 0 and cd_parts[0] else self.country_dms.value
        dms_val = cd_parts[1] if len(cd_parts) > 1 and cd_parts[1] else "Ask First"

        ld_parts = [p.strip() for p in self.likes_dislikes.value.split("|")]
        likes_val = ld_parts[0].replace("Likes:", "").strip() if len(ld_parts) > 0 else self.likes_dislikes.value
        dislikes_val = ld_parts[1].replace("Dislikes:", "").strip() if len(ld_parts) > 1 else "—"

        hobbies_clean = " ".join(self.hobbies.value.strip().splitlines())
        extra_clean = " ".join(self.extra.value.strip().splitlines()) if self.extra.value else "—"

        formatted_intro = (
            f"༶•┈┈⛧┈♛ ᶦⁿᵗʳᵒ ♛┈⛧┈┈•༶\n"
            f"✰ 𝙉𝙖𝙢𝙚 : {name_val}\n"
            f"✰ 𝘼𝙜𝙚 : {age_val}\n"
            f"✰ 𝘾𝙤𝙪𝙣𝙩𝙧𝙮 : {country_val}\n"
            f"✰ 𝙇𝙞𝙠𝙚𝙨 : {likes_val}\n"
            f"✰ 𝘿𝙞𝙨𝙡𝙞𝙠𝙚𝙨 : {dislikes_val}\n"
            f"✰ 𝙃𝙤𝙗𝙗𝙞𝙚𝙨 : {hobbies_clean}\n"
            f"✰ 𝘿𝙈𝙨 : {dms_val}\n"
            f"✰ 𝙉𝙞𝙘𝙠𝙣𝙖𝙢𝙚𝙨 : {nick_val}\n"
            f"✰ 𝙀𝙭𝙩𝙧𝙖 : {extra_clean}"
        )

        embed = discord.Embed(description=formatted_intro, color=discord.Color.orange())
        embed.set_author(name=interaction.user.display_name, icon_url=interaction.user.display_avatar.url)
        embed.set_footer(text=f"User ID: {interaction.user.id}")

        user_id_str = str(interaction.user.id)
        existing_msg_id = cfg["user_intros"].get(user_id_str)

        if existing_msg_id:
            try:
                old_msg = await intro_channel.fetch_message(existing_msg_id)
                await old_msg.edit(content=interaction.user.mention, embed=embed)
                log_event(interaction.guild.name, "INTRO", f"Updated intro card for {interaction.user}", interaction.guild.id)
                await interaction.followup.send("✅ Your existing intro card has been updated!", ephemeral=True)
                return
            except discord.NotFound:
                pass

        new_msg = await intro_channel.send(content=interaction.user.mention, embed=embed)
        cfg["user_intros"][user_id_str] = new_msg.id

        sticky_id = cfg.get("intro_sticky_msg_id")
        if sticky_id:
            try:
                old_sticky = await intro_channel.fetch_message(sticky_id)
                await old_sticky.delete()
            except (discord.NotFound, discord.HTTPException):
                pass

        sticky_embed = discord.Embed(
            title="📝 Introduce Yourself!",
            description="Click the button below to fill out your aesthetic intro card. Chatting is locked here so everyone's intro stays clean.",
            color=discord.Color.dark_orange()
        )
        new_sticky = await intro_channel.send(embed=sticky_embed, view=IntroButtonView())
        cfg["intro_sticky_msg_id"] = new_sticky.id
        update_guild_config(interaction.guild.id, cfg)

        log_event(interaction.guild.name, "INTRO", f"Posted new intro card for {interaction.user}", interaction.guild.id)
        await interaction.followup.send(f"🔥 Your intro has been posted in {intro_channel.mention}!", ephemeral=True)


class IntroButtonView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="📝 Fill / Edit Intro Form", style=discord.ButtonStyle.primary, custom_id="ember_open_intro_modal")
    async def open_modal(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(IntroModal())


# --- SERVER SETUP COG ---
class ServerSetup(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.maintain_verification_vc.start()

    def cog_unload(self):
        self.maintain_verification_vc.cancel()

    async def deploy_dashboard(self, guild: discord.Guild, console_ch: discord.TextChannel):
        cfg = get_guild_config(guild.id)
        old_dash_id = cfg.get("dashboard_msg_id")
        if old_dash_id:
            try:
                old_msg = await console_ch.fetch_message(old_dash_id)
                await old_msg.delete()
            except (discord.NotFound, discord.HTTPException):
                pass

        embed = build_dashboard_embed(guild, cfg)
        msg = await console_ch.send(embed=embed, view=EmberDashboardView(self))
        cfg["dashboard_msg_id"] = msg.id
        update_guild_config(guild.id, cfg)

    async def refresh_dashboard(self, guild: discord.Guild):
        cfg = get_guild_config(guild.id)
        console_id = cfg.get("console_channel_id")
        dash_id = cfg.get("dashboard_msg_id")
        if not console_id or not dash_id:
            return
        console_ch = guild.get_channel(console_id)
        if not isinstance(console_ch, discord.TextChannel):
            return
        try:
            msg = await console_ch.fetch_message(dash_id)
            await msg.edit(embed=build_dashboard_embed(guild, cfg), view=EmberDashboardView(self))
        except (discord.NotFound, discord.HTTPException):
            pass

    async def run_full_upgrade(self, guild: discord.Guild) -> list[str]:
        cfg = get_guild_config(guild.id)
        report = [f"• Linked live logs channel <#{cfg['log_channel_id']}>"]

        refreshed = 0
        for ctype, ch_id in cfg["channels"].items():
            if ch_id:
                ch = guild.get_channel(ch_id)
                if ch:
                    await apply_channel_rules(guild, cfg, ctype, ch)
                    refreshed += 1
        report.append(f"• Patched permissions & mobile thread-locks on `{refreshed}` channel(s)")

        stale_tickets = [uid for uid, ch_id in cfg["active_tickets"].items() if guild.get_channel(ch_id) is None]
        for uid in stale_tickets:
            del cfg["active_tickets"][uid]
        if stale_tickets:
            report.append(f"• Cleaned `{len(stale_tickets)}` stale ticket record(s)")

        bot_role_id = cfg["roles"].get("bot")
        if bot_role_id:
            bot_role = guild.get_role(bot_role_id)
            if bot_role:
                synced = 0
                for m in guild.members:
                    if m.bot and bot_role not in m.roles:
                        try:
                            await m.add_roles(bot_role, reason="Ember Upgrade Bot Role Sync")
                            synced += 1
                        except discord.Forbidden:
                            pass
                report.append(f"• Synced `{bot_role.name}` role to `{synced}` bot(s)")

        ver_vc_id = cfg["channels"].get("verification_vc")
        if ver_vc_id:
            ver_vc = guild.get_channel(ver_vc_id)
            if isinstance(ver_vc, discord.VoiceChannel):
                await self._connect_deafened(guild, ver_vc)
                report.append(f"• Connected deafened to {ver_vc.mention}")

        update_guild_config(guild.id, cfg)
        return report

    async def _connect_deafened(self, guild: discord.Guild, vc: discord.VoiceChannel):
        try:
            if guild.voice_client is not None:
                if not guild.voice_client.is_connected():
                    try:
                        await guild.voice_client.disconnect(force=True)
                    except Exception:
                        pass
                elif guild.voice_client.channel and guild.voice_client.channel.id == vc.id:
                    await guild.change_voice_state(channel=vc, self_deaf=True, self_mute=False)
                    return
                else:
                    await guild.voice_client.move_to(vc)
                    await guild.change_voice_state(channel=vc, self_deaf=True, self_mute=False)
                    return

            await vc.connect(self_deaf=True, self_mute=False, reconnect=True)
            await self.refresh_dashboard(guild)
        except Exception as e:
            log_event(guild.name, "VC-ERROR", f"Failed to hold Verification VC: {e}", guild.id)

    @tasks.loop(seconds=30)
    async def maintain_verification_vc(self):
        for guild in self.bot.guilds:
            cfg = get_guild_config(guild.id)
            vc_id = cfg["channels"].get("verification_vc")
            if vc_id:
                vc = guild.get_channel(vc_id)
                if isinstance(vc, discord.VoiceChannel):
                    if guild.voice_client is None or not guild.voice_client.is_connected() or guild.voice_client.channel.id != vc.id:
                        await self._connect_deafened(guild, vc)

    @maintain_verification_vc.before_loop
    async def before_vc_loop(self):
        await self.bot.wait_until_ready()

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        cfg = get_guild_config(member.guild.id)

        if member.bot:
            bot_role_id = cfg["roles"].get("bot")
            if bot_role_id:
                role = member.guild.get_role(bot_role_id)
                if role:
                    try:
                        await member.add_roles(role, reason="Ember Auto-Role for Bots")
                        log_event(member.guild.name, "BOT-JOIN", f"Assigned '{role.name}' to bot {member}", member.guild.id)
                    except discord.Forbidden:
                        log_event(member.guild.name, "ERROR", f"Missing permission to assign '{role.name}' to bot {member}", member.guild.id)
            return

        applicant_id = cfg["roles"].get("applicant")
        if applicant_id:
            role = member.guild.get_role(applicant_id)
            if role:
                try:
                    await member.add_roles(role, reason="Ember Auto-Role on Join")
                    log_event(member.guild.name, "JOIN", f"Assigned '{role.name}' to {member}", member.guild.id)
                except discord.Forbidden:
                    log_event(member.guild.name, "ERROR", f"Missing permission to assign '{role.name}' to {member}", member.guild.id)

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or message.guild is None:
            return

        cfg = get_guild_config(message.guild.id)
        media_ch_id = cfg["channels"].get("only_media")

        if media_ch_id and message.channel.id == media_ch_id:
            has_attachment = len(message.attachments) > 0
            has_media_link = any(ext in message.content.lower() for ext in ["http://", "https://", ".gif", ".mp4", ".png", ".jpg"])
            if not (has_attachment or has_media_link):
                try:
                    await message.delete()
                    warn = await message.channel.send(f"⚠️ {message.author.mention}, this channel is for **media only** (images/videos/links)!")
                    await asyncio.sleep(4)
                    await warn.delete()
                    log_event(message.guild.name, "MEDIA-GUARD", f"Deleted text-only message from {message.author} in #{message.channel.name}", message.guild.id)
                except (discord.Forbidden, discord.NotFound, discord.HTTPException):
                    pass

async def setup(bot: commands.Bot):
    cog = ServerSetup(bot)
    bot.add_view(IntroButtonView())
    bot.add_view(EmberDashboardView(cog))
    await bot.add_cog(cog)
