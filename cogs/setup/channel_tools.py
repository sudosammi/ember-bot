import discord
from discord.ext import commands
from core.database import get_guild_config, update_guild_config
from core.checks import ember_perm
from core.logger import log_event

class ChannelToolsCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.command(name="lockchannel")
    @ember_perm("lockchannel")
    async def lock_channel(self, ctx: commands.Context, channel: discord.TextChannel):
        await channel.set_permissions(
            ctx.guild.default_role,
            send_messages=False,
            create_public_threads=False,
            create_private_threads=False,
            send_messages_in_threads=False
        )
        cfg = get_guild_config(ctx.guild.id)
        if channel.id not in cfg["locked_channels"]:
            cfg["locked_channels"].append(channel.id)
            update_guild_config(ctx.guild.id, cfg)
        log_event(ctx.guild.name, "LOCK", f"Locked #{channel.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🔒 Locked {channel.mention} (messages & threads disabled).")

    @commands.command(name="unlockchannel")
    @ember_perm("unlockchannel")
    async def unlock_channel(self, ctx: commands.Context, channel: discord.TextChannel):
        await channel.set_permissions(
            ctx.guild.default_role,
            send_messages=None,
            create_public_threads=None,
            create_private_threads=None,
            send_messages_in_threads=None
        )
        cfg = get_guild_config(ctx.guild.id)
        if channel.id in cfg["locked_channels"]:
            cfg["locked_channels"].remove(channel.id)
            update_guild_config(ctx.guild.id, cfg)
        log_event(ctx.guild.name, "UNLOCK", f"Unlocked #{channel.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🔓 Unlocked {channel.mention}.")

    @commands.command(name="lockvc")
    @ember_perm("lockvc")
    async def lock_vc(self, ctx: commands.Context, vc: discord.VoiceChannel):
        await vc.set_permissions(ctx.guild.default_role, connect=False, speak=False)
        cfg = get_guild_config(ctx.guild.id)
        if vc.id not in cfg["locked_vcs"]:
            cfg["locked_vcs"].append(vc.id)
            update_guild_config(ctx.guild.id, cfg)
        log_event(ctx.guild.name, "LOCK-VC", f"Locked VC #{vc.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🔒 Locked Voice Channel {vc.mention}.")

    @commands.command(name="unlockvc")
    @ember_perm("unlockvc")
    async def unlock_vc(self, ctx: commands.Context, vc: discord.VoiceChannel):
        await vc.set_permissions(ctx.guild.default_role, connect=None, speak=None)
        cfg = get_guild_config(ctx.guild.id)
        if vc.id in cfg["locked_vcs"]:
            cfg["locked_vcs"].remove(vc.id)
            update_guild_config(ctx.guild.id, cfg)
        log_event(ctx.guild.name, "UNLOCK-VC", f"Unlocked VC #{vc.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🔓 Unlocked Voice Channel {vc.mention}.")

    @commands.command(name="wlchannel")
    @ember_perm("wlchannel")
    async def wl_channel(self, ctx: commands.Context, channel: discord.abc.GuildChannel, role: discord.Role):
        if isinstance(channel, discord.VoiceChannel):
            await channel.set_permissions(role, view_channel=True, connect=True, speak=True)
        else:
            await channel.set_permissions(role, view_channel=True, send_messages=True, read_message_history=True)
        log_event(ctx.guild.name, "WL-CHANNEL", f"Whitelisted @{role.name} in #{channel.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"✅ Whitelisted {role.mention} in {channel.mention}.")

    @commands.command(name="unwlchannel")
    @ember_perm("unwlchannel")
    async def unwl_channel(self, ctx: commands.Context, channel: discord.abc.GuildChannel, role: discord.Role):
        await channel.set_permissions(role, overwrite=None)
        log_event(ctx.guild.name, "UNWL-CHANNEL", f"Removed @{role.name} from #{channel.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🗑️ Removed {role.mention}'s override in {channel.mention}.")

    @commands.command(name="setonlylistenvc")
    @ember_perm("setonlylistenvc")
    async def set_only_listen_vc(self, ctx: commands.Context, vc: discord.VoiceChannel):
        await vc.set_permissions(ctx.guild.default_role, connect=True, speak=False, use_voice_activation=False)
        for member in ctx.guild.members:
            if member.bot:
                await vc.set_permissions(member, view_channel=True, connect=True, speak=True)
        cfg = get_guild_config(ctx.guild.id)
        if vc.id not in cfg["listen_only_vcs"]:
            cfg["listen_only_vcs"].append(vc.id)
            update_guild_config(ctx.guild.id, cfg)
        log_event(ctx.guild.name, "LISTEN-VC", f"Set #{vc.name} to Listen-Only VC [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🎧 Set {vc.mention} to **Listen-Only VC** (humans muted, bots/whitelisted roles can speak).")

    @commands.command(name="mediachannel")
    @ember_perm("mediachannel")
    async def media_channel(self, ctx: commands.Context, channel: discord.TextChannel):
        cfg = get_guild_config(ctx.guild.id)
        if channel.id in cfg["media_channels"]:
            cfg["media_channels"].remove(channel.id)
            update_guild_config(ctx.guild.id, cfg)
            await ctx.send(f"✅ Disabled **Media-Only** filter on {channel.mention}.")
        else:
            cfg["media_channels"].append(channel.id)
            update_guild_config(ctx.guild.id, cfg)
            await ctx.send(f"🖼️ Enabled **Media-Only** filter on {channel.mention} (plain text will auto-delete).")

    @commands.command(name="slowmode")
    @ember_perm("slowmode")
    async def slowmode(self, ctx: commands.Context, channel: discord.TextChannel, seconds: int):
        clamped = max(0, min(seconds, 21600))
        await channel.edit(slowmode_delay=clamped)
        log_event(ctx.guild.name, "SLOWMODE", f"Set slowmode {clamped}s in #{channel.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"⏱️ Set slowmode in {channel.mention} to **{clamped} second(s)**.")

async def setup(bot: commands.Bot):
    await bot.add_cog(ChannelToolsCog(bot))
