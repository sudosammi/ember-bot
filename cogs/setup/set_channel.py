import discord
from discord import app_commands
from discord.ext import commands
from core.database import get_guild_config, update_guild_config
from core.checks import is_console_channel
from core.permissions import apply_channel_rules
from core.logger import log_event
from cogs.community.intro_card import IntroButtonView

class SetChannelCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="setchannel", description="Bind channel type & auto-apply security/voice permissions")
    @app_commands.describe(channel_type="Select channel function", channel="Target text or voice channel")
    @app_commands.choices(channel_type=[
        app_commands.Choice(name="Verification Channel (Locked chat, Applicant only)", value="verification"),
        app_commands.Choice(name="Verification VC (24/7 Deafened Ember VC)", value="verification_vc"),
        app_commands.Choice(name="General Channel (Verified members chat)", value="general"),
        app_commands.Choice(name="Only Media Channel (Auto-deletes text-only msgs)", value="only_media"),
        app_commands.Choice(name="Music VC Channel (Only Bot role speaks)", value="music_vc"),
        app_commands.Choice(name="Intro Channel (Locked chat + Intro Form)", value="intro"),
        app_commands.Choice(name="Information Channel (Read-only announcements)", value="information"),
        app_commands.Choice(name="Rules Channel (Read-only, threads locked)", value="rules")
    ])
    @app_commands.check(is_console_channel)
    async def set_channel(self, interaction: discord.Interaction, channel_type: app_commands.Choice[str], channel: discord.abc.GuildChannel):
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
            voice_cog = self.bot.get_cog("VoiceKeeperCog")
            if voice_cog:
                await voice_cog.connect_deafened(interaction.guild, channel)

        log_event(interaction.guild.name, "SETUP", f"Configured {channel_type.name} -> #{channel.name}", interaction.guild.id)
        await interaction.followup.send(f"✅ **{channel_type.name}** configured on {channel.mention}!")

async def setup(bot: commands.Bot):
    await bot.add_cog(SetChannelCog(bot))
