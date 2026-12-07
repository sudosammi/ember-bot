import discord
from discord.ext import commands
from core.database import get_guild_config, update_guild_config
from core.checks import ember_perm
from core.logger import log_event

class ChannelToolsCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.command(name="lock", aliases=["lockchannel"])
    @ember_perm("lockchannel", console_only=False)
    async def lock_channel(self, ctx: commands.Context, channel: discord.TextChannel | None = None):
        target = channel or ctx.channel
        await target.set_permissions(
            ctx.guild.default_role,
            send_messages=False,
            create_public_threads=False,
            create_private_threads=False,
            send_messages_in_threads=False
        )
        cfg = get_guild_config(ctx.guild.id)
        if target.id not in cfg["locked_channels"]:
            cfg["locked_channels"].append(target.id)
            update_guild_config(ctx.guild.id, cfg)
        log_event(ctx.guild.name, "LOCK", f"Locked #{target.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🔒 Locked {target.mention} (messages & threads disabled).")

    @commands.command(name="unlock", aliases=["unlockchannel"])
    @ember_perm("unlockchannel", console_only=False)
    async def unlock_channel(self, ctx: commands.Context, channel: discord.TextChannel | None = None):
        target = channel or ctx.channel
        await target.set_permissions(
            ctx.guild.default_role,
            send_messages=None,
            create_public_threads=None,
            create_private_threads=None,
            send_messages_in_threads=None
        )
        cfg = get_guild_config(ctx.guild.id)
        if target.id in cfg["locked_channels"]:
            cfg["locked_channels"].remove(target.id)
            update_guild_config(ctx.guild.id, cfg)
        log_event(ctx.guild.name, "UNLOCK", f"Unlocked #{target.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🔓 Unlocked {target.mention}.")

    @commands.command(name="lockvc")
    @ember_perm("lockvc", console_only=False)
    async def lock_vc(self, ctx: commands.Context, vc: discord.VoiceChannel | None = None):
        target_vc = vc or (ctx.author.voice.channel if ctx.author.voice else None)
        if not isinstance(target_vc, discord.VoiceChannel):
            await ctx.send("❌ Mention a `#vc` or join a voice channel first.")
            return
        await target_vc.set_permissions(ctx.guild.default_role, connect=False, speak=False)
        cfg = get_guild_config(ctx.guild.id)
        if target_vc.id not in cfg["locked_vcs"]:
            cfg["locked_vcs"].append(target_vc.id)
            update_guild_config(ctx.guild.id, cfg)
        log_event(ctx.guild.name, "LOCK-VC", f"Locked VC #{target_vc.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🔒 Locked Voice Channel {target_vc.mention}.")

    @commands.command(name="unlockvc")
    @ember_perm("unlockvc", console_only=False)
    async def unlock_vc(self, ctx: commands.Context, vc: discord.VoiceChannel | None = None):
        target_vc = vc or (ctx.author.voice.channel if ctx.author.voice else None)
        if not isinstance(target_vc, discord.VoiceChannel):
            await ctx.send("❌ Mention a `#vc` or join a voice channel first.")
            return
        await target_vc.set_permissions(ctx.guild.default_role, connect=None, speak=None)
        cfg = get_guild_config(ctx.guild.id)
        if target_vc.id in cfg["locked_vcs"]:
            cfg["locked_vcs"].remove(target_vc.id)
            update_guild_config(ctx.guild.id, cfg)
        log_event(ctx.guild.name, "UNLOCK-VC", f"Unlocked VC #{target_vc.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🔓 Unlocked Voice Channel {target_vc.mention}.")

    @commands.command(name="wlchannel")
    @ember_perm("wlchannel", console_only=False)
    async def wl_channel(self, ctx: commands.Context, channel: discord.abc.GuildChannel, role: discord.Role):
        if isinstance(channel, discord.VoiceChannel):
            await channel.set_permissions(role, view_channel=True, connect=True, speak=True)
        else:
            await channel.set_permissions(role, view_channel=True, send_messages=True, read_message_history=True)
        log_event(ctx.guild.name, "WL-CHANNEL", f"Whitelisted @{role.name} in #{channel.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"✅ Whitelisted {role.mention} in {channel.mention}.")

    @commands.command(name="unwlchannel")
    @ember_perm("unwlchannel", console_only=False)
    async def unwl_channel(self, ctx: commands.Context, channel: discord.abc.GuildChannel, role: discord.Role):
        await channel.set_permissions(role, overwrite=None)
        log_event(ctx.guild.name, "UNWL-CHANNEL", f"Removed @{role.name} from #{channel.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🗑️ Removed {role.mention}'s override in {channel.mention}.")

    @commands.command(name="setonlylistenvc")
    @ember_perm("setonlylistenvc", console_only=False)
    async def set_only_listen_vc(self, ctx: commands.Context, vc: discord.VoiceChannel | None = None):
        target_vc = vc or (ctx.author.voice.channel if ctx.author.voice else None)
        if not isinstance(target_vc, discord.VoiceChannel):
            await ctx.send("❌ Mention a `#vc` or join a voice channel first.")
            return
        await target_vc.set_permissions(ctx.guild.default_role, connect=True, speak=False, use_voice_activation=False)
        for member in ctx.guild.members:
            if member.bot:
                await target_vc.set_permissions(member, view_channel=True, connect=True, speak=True)
        cfg = get_guild_config(ctx.guild.id)
        if target_vc.id not in cfg["listen_only_vcs"]:
            cfg["listen_only_vcs"].append(target_vc.id)
            update_guild_config(ctx.guild.id, cfg)
        log_event(ctx.guild.name, "LISTEN-VC", f"Set #{target_vc.name} to Listen-Only VC [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🎧 Set {target_vc.mention} to **Listen-Only VC**.")

    @commands.command(name="mediachannel")
    @ember_perm("mediachannel", console_only=False)
    async def media_channel(self, ctx: commands.Context, channel: discord.TextChannel | None = None):
        target = channel or ctx.channel
        cfg = get_guild_config(ctx.guild.id)
        if target.id in cfg["media_channels"]:
            cfg["media_channels"].remove(target.id)
            update_guild_config(ctx.guild.id, cfg)
            await ctx.send(f"✅ Disabled **Media-Only** filter on {target.mention}.")
        else:
            cfg["media_channels"].append(target.id)
            update_guild_config(ctx.guild.id, cfg)
            await ctx.send(f"🖼️ Enabled **Media-Only** filter on {target.mention}.")

    @commands.command(name="slowmode")
    @ember_perm("slowmode", console_only=False)
    async def slowmode(self, ctx: commands.Context, seconds: int, channel: discord.TextChannel | None = None):
        target = channel or ctx.channel
        clamped = max(0, min(seconds, 21600))
        await target.edit(slowmode_delay=clamped)
        log_event(ctx.guild.name, "SLOWMODE", f"Set slowmode {clamped}s in #{target.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"⏱️ Set slowmode in {target.mention} to **{clamped} second(s)**.")

async def setup(bot: commands.Bot):
    await bot.add_cog(ChannelToolsCog(bot))
