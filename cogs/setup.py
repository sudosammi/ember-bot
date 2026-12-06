import asyncio
import discord
from discord import app_commands
from discord.ext import commands, tasks
from utils import get_guild_config, update_guild_config, is_console_channel, log_event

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
            await channel.set_permissions(
                applicant_role,
                view_channel=True,
                connect=True,
                speak=True,
                use_voice_activation=False
            )
        if verified_role:
            await channel.set_permissions(verified_role, view_channel=False, connect=False, speak=False)
        await channel.set_permissions(guild.me, view_channel=True, connect=True, speak=True, deafen_members=True)
        for uid in cfg.get("vc_managers", []):
            member = guild.get_member(int(uid))
            if member:
                await channel.set_permissions(
                    member,
                    view_channel=True,
                    connect=True,
                    speak=True,
                    use_voice_activation=True,
                    mute_members=True,
                    move_members=True
                )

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


class IntroModal(discord.ui.Modal, title="🔥 Campfire Intro Card"):
    name_age = discord.ui.TextInput(
        label="Name, Nicknames & Age",
        placeholder="e.g. Sammi (Sam) | 20",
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


class ServerSetup(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.maintain_verification_vc.start()

    def cog_unload(self):
        self.maintain_verification_vc.cancel()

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

    @app_commands.command(name="setrole", description="Configure core server roles (Applicant / Verified / Bot)")
    @app_commands.describe(role_type="Select which role slot to bind", role="Target Discord role")
    @app_commands.choices(role_type=[
        app_commands.Choice(name="Applicant (Auto-assigned to humans on join)", value="applicant"),
        app_commands.Choice(name="Verified (Granted after verification)", value="verified"),
        app_commands.Choice(name="Bot Role (Auto-assigned to bots + Music VC speak)", value="bot")
    ])
    @app_commands.check(is_console_channel)
    async def set_role(self, interaction: discord.Interaction, role_type: app_commands.Choice[str], role: discord.Role):
        await interaction.response.defer()
        cfg = get_guild_config(interaction.guild.id)
        cfg["roles"][role_type.value] = role.id
        update_guild_config(interaction.guild.id, cfg)

        if role_type.value == "bot":
            assigned_count = 0
            for member in interaction.guild.members:
                if member.bot and role not in member.roles:
                    try:
                        await member.add_roles(role, reason="Ember Bot Role Sync")
                        assigned_count += 1
                    except discord.Forbidden:
                        pass
            music_vc_id = cfg["channels"].get("music_vc")
            if music_vc_id:
                music_vc = interaction.guild.get_channel(music_vc_id)
                if music_vc:
                    await apply_channel_rules(interaction.guild, cfg, "music_vc", music_vc)
            log_event(interaction.guild.name, "SETUP", f"Set Bot role -> @{role.name} (synced {assigned_count} existing bots)", interaction.guild.id)
            await interaction.followup.send(f"✅ Bound **{role_type.name}** to `{role.name}` and synced `{assigned_count}` existing bot(s).")
            return

        log_event(interaction.guild.name, "SETUP", f"Set role '{role_type.value}' -> @{role.name}", interaction.guild.id)
        await interaction.followup.send(f"✅ Bound **{role_type.name}** to `{role.name}`.")

    @app_commands.command(name="setchannel", description="Configure channel type & auto-apply security/voice restrictions")
    @app_commands.describe(channel_type="Select channel function", channel="Target text or voice channel")
    @app_commands.choices(channel_type=[
        app_commands.Choice(name="Verification Channel (Locked chat, Applicant only)", value="verification"),
        app_commands.Choice(name="Verification VC (24/7 Deafened Ember VC for Applicants)", value="verification_vc"),
        app_commands.Choice(name="General Channel (Verified members chat)", value="general"),
        app_commands.Choice(name="Only Media Channel (Auto-deletes text-only msgs)", value="only_media"),
        app_commands.Choice(name="Music VC Channel (Only Bot role speaks, members muted)", value="music_vc"),
        app_commands.Choice(name="Intro Channel (Locked chat + Pop-up Intro Form)", value="intro"),
        app_commands.Choice(name="Information Channel (Read-only announcements)", value="information"),
        app_commands.Choice(name="Rules Channel (Read-only, threads locked)", value="rules")
    ])
    @app_commands.check(is_console_channel)
    async def set_channel(
        self,
        interaction: discord.Interaction,
        channel_type: app_commands.Choice[str],
        channel: discord.abc.GuildChannel
    ):
        await interaction.response.defer()
        cfg = get_guild_config(interaction.guild.id)
        ctype = channel_type.value

        vc_types = ["music_vc", "verification_vc"]
        if ctype in vc_types and not isinstance(channel, discord.VoiceChannel):
            await interaction.followup.send(f"❌ Please select a **Voice Channel** for `{channel_type.name}`.")
            return
        if ctype not in vc_types and not isinstance(channel, discord.TextChannel):
            await interaction.followup.send("❌ Please select a **Text Channel** for this option.")
            return

        await apply_channel_rules(interaction.guild, cfg, ctype, channel)

        if ctype == "intro":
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

        cfg["channels"][ctype] = channel.id
        update_guild_config(interaction.guild.id, cfg)

        if ctype == "verification_vc":
            await self._connect_deafened(interaction.guild, channel)

        log_event(interaction.guild.name, "SETUP", f"Configured {channel_type.name} -> #{channel.name}", interaction.guild.id)
        await interaction.followup.send(
            f"✅ **{channel_type.name}** configured on {channel.mention} with automated permissions!"
        )

    @app_commands.command(name="vcmanager", description="Add or remove a human/bot manager in Verification VC")
    @app_commands.describe(action="Add or remove VC manager access", target="Human member or Bot (including Ember)")
    @app_commands.choices(action=[
        app_commands.Choice(name="Add Manager (Can join, speak & manage Verification VC)", value="add"),
        app_commands.Choice(name="Remove Manager (Revoke Verification VC override)", value="remove")
    ])
    @app_commands.check(is_console_channel)
    async def vc_manager(self, interaction: discord.Interaction, action: app_commands.Choice[str], target: discord.Member):
        await interaction.response.defer()
        cfg = get_guild_config(interaction.guild.id)
        vc_id = cfg["channels"].get("verification_vc")

        if not vc_id:
            await interaction.followup.send("❌ Set a `Verification VC` first using `/setchannel`.")
            return

        vc = interaction.guild.get_channel(vc_id)
        if not isinstance(vc, discord.VoiceChannel):
            await interaction.followup.send("❌ Configured Verification VC no longer exists.")
            return

        uid_str = str(target.id)
        if action.value == "add":
            if uid_str not in cfg["vc_managers"]:
                cfg["vc_managers"].append(uid_str)
            await vc.set_permissions(
                target,
                view_channel=True,
                connect=True,
                speak=True,
                use_voice_activation=True,
                mute_members=True,
                move_members=True
            )
            update_guild_config(interaction.guild.id, cfg)
            log_event(interaction.guild.name, "VC-MANAGER", f"Added {target} to Verification VC managers", interaction.guild.id)
            await interaction.followup.send(f"✅ Added {target.mention} as a **Verification VC Manager** in {vc.mention}.")
        else:
            if uid_str in cfg["vc_managers"]:
                cfg["vc_managers"].remove(uid_str)
            await vc.set_permissions(target, overwrite=None)
            update_guild_config(interaction.guild.id, cfg)
            log_event(interaction.guild.name, "VC-MANAGER", f"Removed {target} from Verification VC managers", interaction.guild.id)
            await interaction.followup.send(f"🗑️ Removed {target.mention} from **Verification VC Managers**.")

    @app_commands.command(name="emberupgrade", description="Upgrade an existing server setup with latest v2.2 channels, thread locks & permissions")
    @app_commands.check(is_console_channel)
    async def ember_upgrade(self, interaction: discord.Interaction):
        await interaction.response.defer()
        guild = interaction.guild
        cfg = get_guild_config(guild.id)
        report = []

        log_ch = guild.get_channel(cfg["log_channel_id"]) if cfg.get("log_channel_id") else None
        if log_ch is None:
            log_ch = discord.utils.get(guild.text_channels, name="ember-logs")
        if log_ch is None:
            overwrites = {
                guild.default_role: discord.PermissionOverwrite(
                    view_channel=False,
                    send_messages=False,
                    create_public_threads=False,
                    create_private_threads=False,
                    send_messages_in_threads=False
                ),
                guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True)
            }
            for role in guild.roles:
                if role.permissions.administrator:
                    overwrites[role] = discord.PermissionOverwrite(view_channel=True, send_messages=True)
            log_ch = await guild.create_text_channel(
                name="ember-logs",
                overwrites=overwrites,
                topic="📜 Ember Live Server Terminal Logs (Joins, Security, Setup & Moderation)."
            )
            cfg["log_channel_id"] = log_ch.id
            report.append(f"• Created live logs channel {log_ch.mention}")
        else:
            cfg["log_channel_id"] = log_ch.id
            report.append(f"• Linked existing logs channel {log_ch.mention}")

        refreshed = 0
        for ctype, ch_id in cfg["channels"].items():
            if ch_id:
                ch = guild.get_channel(ch_id)
                if ch:
                    await apply_channel_rules(guild, cfg, ctype, ch)
                    refreshed += 1
        report.append(f"• Patched permissions & thread-locks on `{refreshed}` configured channel(s)")

        # Clean up any orphaned ticket entries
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
        else:
            report.append("• ⚠️ `Bot Role` not bound yet — run `/setrole` -> `Bot Role`")

        ver_vc_id = cfg["channels"].get("verification_vc")
        if ver_vc_id:
            ver_vc = guild.get_channel(ver_vc_id)
            if isinstance(ver_vc, discord.VoiceChannel):
                await self._connect_deafened(guild, ver_vc)
                report.append(f"• Connected deafened to {ver_vc.mention}")
        else:
            report.append("• ⚠️ `Verification VC` not set yet — optional via `/setchannel`")

        update_guild_config(guild.id, cfg)
        log_event(guild.name, "UPGRADE", "Completed v2.2 server schema & permission upgrade", guild.id)

        embed = discord.Embed(
            title="🚀 Ember v2.2 Server Upgrade Complete",
            description="\n".join(report),
            color=discord.Color.green()
        )
        await interaction.followup.send(embed=embed)

    @app_commands.command(name="emberstatus", description="Inspect Ember v2.2 health, bound roles, channels & voice connection")
    @app_commands.check(is_console_channel)
    async def ember_status(self, interaction: discord.Interaction):
        await interaction.response.defer()
        guild = interaction.guild
        cfg = get_guild_config(guild.id)

        try:
            import nacl
            voice_lib = "✅ PyNaCl Loaded"
        except ImportError:
            voice_lib = "❌ PyNaCl Missing"

        vc_status = "⚪ Not Configured"
        ver_vc_id = cfg["channels"].get("verification_vc")
        if ver_vc_id:
            if guild.voice_client and guild.voice_client.is_connected() and guild.voice_client.channel.id == ver_vc_id:
                vc_status = f"🟢 Connected Deafened (<#{ver_vc_id}>)"
            else:
                vc_status = f"🟡 Disconnected (<#{ver_vc_id}>)"

        roles_lines = []
        for rkey in ["applicant", "verified", "bot"]:
            rid = cfg["roles"].get(rkey)
            roles_lines.append(f"• **{rkey.title()}:** {f'<@&{rid}>' if rid else '❌ Unset'}")

        ch_lines = []
        for ckey, cid in cfg["channels"].items():
            ch_lines.append(f"• **{ckey}:** {f'<#{cid}>' if cid else '—'}")

        embed = discord.Embed(title="📊 Ember v2.2 Diagnostics", color=discord.Color.orange())
        embed.add_field(name="System & Voice", value=f"• **Latency:** `{round(self.bot.latency * 1000)}ms`\n• **Voice Lib:** {voice_lib}\n• **Verification VC:** {vc_status}\n• **Open Tickets:** `{len(cfg['active_tickets'])}`", inline=False)
        embed.add_field(name="Bound Roles", value="\n".join(roles_lines), inline=True)
        embed.add_field(name="Bound Channels", value="\n".join(ch_lines), inline=True)
        await interaction.followup.send(embed=embed)

async def setup(bot: commands.Bot):
    bot.add_view(IntroButtonView())
    await bot.add_cog(ServerSetup(bot))
