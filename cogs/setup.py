import discord
from discord import app_commands
from discord.ext import commands
from utils import get_guild_config, update_guild_config, is_console_channel, log_event

# --- AESTHETIC INTRO FORM MODAL ---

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

        # Split inputs gracefully for the aesthetic template
        na_parts = [p.strip() for p in self.name_age.value.split("|")]
        name_val = na_parts[0] if len(na_parts) > 0 else self.name_age.value
        age_val = na_parts[1] if len(na_parts) > 1 else "—"

        cd_parts = [p.strip() for p in self.country_dms.value.split("|")]
        country_val = cd_parts[0] if len(cd_parts) > 0 else self.country_dms.value
        dms_val = cd_parts[1] if len(cd_parts) > 1 else "Ask First"

        ld_parts = [p.strip() for p in self.likes_dislikes.value.split("|")]
        likes_val = ld_parts[0].replace("Likes:", "").strip() if len(ld_parts) > 0 else self.likes_dislikes.value
        dislikes_val = ld_parts[1].replace("Dislikes:", "").strip() if len(ld_parts) > 1 else "—"

        extra_val = self.extra.value.strip() if self.extra.value else "—"

        formatted_intro = (
            f"༶•┈┈⛧┈♛ ᶦⁿᵗʳᵒ ♛┈⛧┈┈•༶\n"
            f"✰ 𝙉𝙖𝙢𝙚 : {name_val}\n"
            f"✰ 𝘼𝙜𝙚 : {age_val}\n"
            f"✰ 𝘾𝙤𝙪𝙣𝙩𝙧𝙮 : {country_val}\n"
            f"✰ 𝙇𝙞𝙠𝙚𝙨 : {likes_val}\n"
            f"✰ 𝘿𝙞𝙨𝙡𝙞𝙠𝙚𝙨 : {dislikes_val}\n"
            f"✰ 𝙃𝙤𝙗𝙗𝙞𝙚𝙨 : {self.hobbies.value.strip()}\n"
            f"✰ 𝘿𝙈𝙨 : {dms_val}\n"
            f"✰ 𝙉𝙞𝙘𝙠𝙣𝙖𝙢𝙚𝙨 : {name_val}\n"
            f"✰ 𝙀𝙭𝙩𝙧𝙖 : {extra_val}"
        )

        embed = discord.Embed(description=formatted_intro, color=discord.Color.orange())
        embed.set_author(name=interaction.user.display_name, icon_url=interaction.user.display_avatar.url)
        embed.set_footer(text=f"User ID: {interaction.user.id}")

        user_id_str = str(interaction.user.id)
        existing_msg_id = cfg["user_intros"].get(user_id_str)

        # Edit existing intro if user already submitted before
        if existing_msg_id:
            try:
                old_msg = await intro_channel.fetch_message(existing_msg_id)
                await old_msg.edit(content=interaction.user.mention, embed=embed)
                log_event(interaction.guild.name, "INTRO", f"Updated intro card for {interaction.user}")
                await interaction.followup.send("✅ Your existing intro card has been updated!", ephemeral=True)
                return
            except discord.NotFound:
                pass

        # Post new intro and refresh sticky button at bottom
        new_msg = await intro_channel.send(content=interaction.user.mention, embed=embed)
        cfg["user_intros"][user_id_str] = new_msg.id

        sticky_id = cfg.get("intro_sticky_msg_id")
        if sticky_id:
            try:
                old_sticky = await intro_channel.fetch_message(sticky_id)
                await old_sticky.delete()
            except discord.NotFound:
                pass

        sticky_embed = discord.Embed(
            title="📝 Introduce Yourself!",
            description="Click the button below to fill out your aesthetic intro card. Chatting is locked here so everyone's intro stays clean.",
            color=discord.Color.dark_orange()
        )
        new_sticky = await intro_channel.send(embed=sticky_embed, view=IntroButtonView())
        cfg["intro_sticky_msg_id"] = new_sticky.id
        update_guild_config(interaction.guild.id, cfg)

        log_event(interaction.guild.name, "INTRO", f"Posted new intro card for {interaction.user}")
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

    # Auto-assign Applicant role on join (Multi-Server)
    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        if member.bot:
            return
        cfg = get_guild_config(member.guild.id)
        applicant_id = cfg["roles"].get("applicant")
        if applicant_id:
            role = member.guild.get_role(applicant_id)
            if role:
                try:
                    await member.add_roles(role, reason="Ember Auto-Role on Join")
                    log_event(member.guild.name, "JOIN", f"Assigned '{role.name}' to {member}")
                except discord.Forbidden:
                    log_event(member.guild.name, "ERROR", f"Missing permission to assign '{role.name}' to {member}")

    # Enforce Only-Media Channel Filter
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
                    await warn.delete(delay=4)
                    log_event(message.guild.name, "MEDIA-GUARD", f"Deleted text-only message from {message.author} in #{message.channel.name}")
                except discord.Forbidden:
                    pass

    # 1. /setrole
    @app_commands.command(name="setrole", description="Configure core server roles (Applicant / Verified)")
    @app_commands.describe(role_type="Select which role slot to bind", role="Target Discord role")
    @app_commands.choices(role_type=[
        app_commands.Choice(name="Applicant (Auto-assigned on join)", value="applicant"),
        app_commands.Choice(name="Verified (Granted after verification)", value="verified")
    ])
    @app_commands.check(is_console_channel)
    async def set_role(self, interaction: discord.Interaction, role_type: app_commands.Choice[str], role: discord.Role):
        await interaction.response.defer()
        cfg = get_guild_config(interaction.guild.id)
        cfg["roles"][role_type.value] = role.id
        update_guild_config(interaction.guild.id, cfg)

        log_event(interaction.guild.name, "SETUP", f"Set role '{role_type.value}' -> @{role.name}")
        await interaction.followup.send(f"✅ Bound **{role_type.name}** to `{role.name}`.")

    # 2. /setchannel (Unified 7-Channel Configurator)
    @app_commands.command(name="setchannel", description="Configure channel type & auto-apply security/voice restrictions")
    @app_commands.describe(channel_type="Select channel function", channel="Target text or voice channel")
    @app_commands.choices(channel_type=[
        app_commands.Choice(name="Verification Channel (Locked chat, Applicant only)", value="verification"),
        app_commands.Choice(name="General Channel (Verified members chat)", value="general"),
        app_commands.Choice(name="Only Media Channel (Auto-deletes text-only msgs)", value="only_media"),
        app_commands.Choice(name="Music VC Channel (Auto-mutes members, listen only)", value="music_vc"),
        app_commands.Choice(name="Intro Channel (Locked chat + Pop-up Intro Form)", value="intro"),
        app_commands.Choice(name="Information Channel (Read-only announcements)", value="information"),
        app_commands.Choice(name="Rules Channel (Read-only for everyone)", value="rules")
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

        applicant_role = interaction.guild.get_role(cfg["roles"]["applicant"]) if cfg["roles"]["applicant"] else None
        verified_role = interaction.guild.get_role(cfg["roles"]["verified"]) if cfg["roles"]["verified"] else None
        everyone = interaction.guild.default_role

        # Validate Voice vs Text
        if ctype == "music_vc" and not isinstance(channel, discord.VoiceChannel):
            await interaction.followup.send("❌ Please select a **Voice Channel** for `Music VC Channel`.")
            return
        if ctype != "music_vc" and not isinstance(channel, discord.TextChannel):
            await interaction.followup.send("❌ Please select a **Text Channel** for this option.")
            return

        # Apply Permissions Automatically
        if ctype == "verification":
            await channel.set_permissions(everyone, view_channel=False, send_messages=False)
            if applicant_role:
                await channel.set_permissions(applicant_role, view_channel=True, send_messages=False, read_message_history=True)
            if verified_role:
                await channel.set_permissions(verified_role, view_channel=False)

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
            for member in interaction.guild.members:
                if member.bot:
                    await channel.set_permissions(member, view_channel=True, connect=True, speak=True)

        elif ctype == "intro":
            await channel.set_permissions(everyone, view_channel=False, send_messages=False)
            if verified_role:
                await channel.set_permissions(verified_role, view_channel=True, send_messages=False, read_message_history=True)
            sticky_embed = discord.Embed(
                title="📝 Introduce Yourself!",
                description="Click the button below to fill out your aesthetic intro card. Chatting is locked here so everyone's intro stays clean.",
                color=discord.Color.dark_orange()
            )
            msg = await channel.send(embed=sticky_embed, view=IntroButtonView())
            cfg["intro_sticky_msg_id"] = msg.id

        elif ctype == "information":
            await channel.set_permissions(everyone, view_channel=False, send_messages=False)
            if verified_role:
                await channel.set_permissions(verified_role, view_channel=True, send_messages=False, add_reactions=True, read_message_history=True)

        elif ctype == "rules":
            await channel.set_permissions(everyone, view_channel=True, send_messages=False, read_message_history=True)

        cfg["channels"][ctype] = channel.id
        update_guild_config(interaction.guild.id, cfg)

        log_event(interaction.guild.name, "SETUP", f"Configured {channel_type.name} -> #{channel.name}")
        await interaction.followup.send(
            f"✅ **{channel_type.name}** configured on {channel.mention} with automated permissions!"
        )

async def setup(bot: commands.Bot):
    bot.add_view(IntroButtonView())
    await bot.add_cog(ServerSetup(bot))
