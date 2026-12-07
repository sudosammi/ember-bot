import discord
from discord.ext import commands
from core.database import get_guild_config, update_guild_config
from core.checks import ember_perm
from core.logger import log_event

class ChannelToolsCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.hybrid_command(name="lock", aliases=["lockchannel"], description="Lock channel for @everyone & all roles below Ember")
    @ember_perm("lock", console_only=False)
    async def lock_channel(self, ctx: commands.Context, channel: discord.TextChannel | None = None):
        target = channel or ctx.channel
        cfg = get_guild_config(ctx.guild.id)
        whitelisted_ids = set(cfg.get("channel_wl", {}).get(str(target.id), []))
        bot_top_role = ctx.guild.me.top_role

        # Lock @everyone + every role below Ember's role (except whitelisted roles)
        for role in ctx.guild.roles:
            if role.id in whitelisted_ids:
                continue
            if role.is_default() or role < bot_top_role:
                ow = target.overwrites_for(role)
                ow.send_messages = False
                ow.create_public_threads = False
                ow.create_private_threads = False
                ow.send_messages_in_threads = False
                try:
                    await target.set_permissions(role, overwrite=ow, reason=f"Locked by {ctx.author}")
                except discord.Forbidden:
                    pass

        if target.id not in cfg["locked_channels"]:
            cfg["locked_channels"].append(target.id)
            update_guild_config(ctx.guild.id, cfg)

        log_event(ctx.guild.name, "LOCK", f"Locked #{target.name} for all roles below Ember [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🔒 Locked {target.mention} for **@everyone** and all roles below {bot_top_role.mention}.")

    @commands.hybrid_command(name="unlock", aliases=["unlockchannel"], description="Unlock channel for @everyone & roles below Ember")
    @ember_perm("unlock", console_only=False)
    async def unlock_channel(self, ctx: commands.Context, channel: discord.TextChannel | None = None):
        target = channel or ctx.channel
        cfg = get_guild_config(ctx.guild.id)
        bot_top_role = ctx.guild.me.top_role

        for role in ctx.guild.roles:
            if role.is_default() or role < bot_top_role:
                ow = target.overwrites_for(role)
                ow.send_messages = None
                ow.create_public_threads = None
                ow.create_private_threads = None
                ow.send_messages_in_threads = None
                try:
                    if ow.is_empty():
                        await target.set_permissions(role, overwrite=None, reason=f"Unlocked by {ctx.author}")
                    else:
                        await target.set_permissions(role, overwrite=ow, reason=f"Unlocked by {ctx.author}")
                except discord.Forbidden:
                    pass

        if target.id in cfg["locked_channels"]:
            cfg["locked_channels"].remove(target.id)
            update_guild_config(ctx.guild.id, cfg)

        log_event(ctx.guild.name, "UNLOCK", f"Unlocked #{target.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🔓 Unlocked {target.mention}.")

    @commands.hybrid_command(name="lockvc", description="Lock Voice Channel for @everyone & roles below Ember")
    @ember_perm("lockvc", console_only=False)
    async def lock_vc(self, ctx: commands.Context, vc: discord.VoiceChannel | None = None):
        target_vc = vc or (ctx.author.voice.channel if ctx.author.voice else None)
        if not isinstance(target_vc, discord.VoiceChannel):
            await ctx.send("❌ Mention a `#vc` or join a voice channel first.")
            return

        cfg = get_guild_config(ctx.guild.id)
        whitelisted_ids = set(cfg.get("channel_wl", {}).get(str(target_vc.id), []))
        bot_top_role = ctx.guild.me.top_role

        for role in ctx.guild.roles:
            if role.id in whitelisted_ids:
                continue
            if role.is_default() or role < bot_top_role:
                ow = target_vc.overwrites_for(role)
                ow.connect = False
                ow.speak = False
                try:
                    await target_vc.set_permissions(role, overwrite=ow, reason=f"VC Locked by {ctx.author}")
                except discord.Forbidden:
                    pass

        if target_vc.id not in cfg["locked_vcs"]:
            cfg["locked_vcs"].append(target_vc.id)
            update_guild_config(ctx.guild.id, cfg)

        log_event(ctx.guild.name, "LOCK-VC", f"Locked VC #{target_vc.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🔒 Locked Voice Channel {target_vc.mention} for roles below {bot_top_role.mention}.")

    @commands.hybrid_command(name="unlockvc", description="Unlock Voice Channel")
    @ember_perm("unlockvc", console_only=False)
    async def unlock_vc(self, ctx: commands.Context, vc: discord.VoiceChannel | None = None):
        target_vc = vc or (ctx.author.voice.channel if ctx.author.voice else None)
        if not isinstance(target_vc, discord.VoiceChannel):
            await ctx.send("❌ Mention a `#vc` or join a voice channel first.")
            return

        cfg = get_guild_config(ctx.guild.id)
        bot_top_role = ctx.guild.me.top_role

        for role in ctx.guild.roles:
            if role.is_default() or role < bot_top_role:
                ow = target_vc.overwrites_for(role)
                ow.connect = None
                ow.speak = None
                try:
                    if ow.is_empty():
                        await target_vc.set_permissions(role, overwrite=None)
                    else:
                        await target_vc.set_permissions(role, overwrite=ow)
                except discord.Forbidden:
                    pass

        if target_vc.id in cfg["locked_vcs"]:
            cfg["locked_vcs"].remove(target_vc.id)
            update_guild_config(ctx.guild.id, cfg)

        log_event(ctx.guild.name, "UNLOCK-VC", f"Unlocked VC #{target_vc.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🔓 Unlocked Voice Channel {target_vc.mention}.")

    @commands.hybrid_command(name="wlchannel", description="Whitelist a role to speak/connect in a locked text or voice channel")
    @ember_perm("wlchannel", console_only=False)
    async def wl_channel(self, ctx: commands.Context, role: discord.Role, channel: discord.TextChannel | None = None, vc: discord.VoiceChannel | None = None):
        target = vc or channel or ctx.channel
        cfg = get_guild_config(ctx.guild.id)
        wl_list = cfg.setdefault("channel_wl", {}).setdefault(str(target.id), [])
        if role.id not in wl_list:
            wl_list.append(role.id)
            update_guild_config(ctx.guild.id, cfg)

        if isinstance(target, discord.VoiceChannel):
            await target.set_permissions(role, view_channel=True, connect=True, speak=True)
        else:
            await target.set_permissions(role, view_channel=True, send_messages=True, read_message_history=True)
        log_event(ctx.guild.name, "WL-CHANNEL", f"Whitelisted @{role.name} in #{target.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"✅ Whitelisted {role.mention} in {target.mention}.")

    @commands.hybrid_command(name="unwlchannel", description="Remove a role's whitelist override from a channel or VC")
    @ember_perm("unwlchannel", console_only=False)
    async def unwl_channel(self, ctx: commands.Context, role: discord.Role, channel: discord.TextChannel | None = None, vc: discord.VoiceChannel | None = None):
        target = vc or channel or ctx.channel
        cfg = get_guild_config(ctx.guild.id)
        wl_list = cfg.get("channel_wl", {}).get(str(target.id), [])
        if role.id in wl_list:
            wl_list.remove(role.id)
            update_guild_config(ctx.guild.id, cfg)

        await target.set_permissions(role, overwrite=None)
        log_event(ctx.guild.name, "UNWL-CHANNEL", f"Removed @{role.name} from #{target.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🗑️ Removed {role.mention}'s override in {target.mention}.")

    @commands.hybrid_command(name="setonlylistenvc", description="Mute all humans in a VC so only bots/whitelisted roles speak")
    @ember_perm("setonlylistenvc", console_only=False)
    async def set_only_listen_vc(self, ctx: commands.Context, vc: discord.VoiceChannel | None = None):
        target_vc = vc or (ctx.author.voice.channel if ctx.author.voice else None)
        if not isinstance(target_vc, discord.VoiceChannel):
            await ctx.send("❌ Mention a `#vc` or join a voice channel first.")
            return

        cfg = get_guild_config(ctx.guild.id)
        whitelisted_ids = set(cfg.get("channel_wl", {}).get(str(target_vc.id), []))
        bot_top_role = ctx.guild.me.top_role

        for role in ctx.guild.roles:
            if role.id in whitelisted_ids:
                continue
            if role.is_default() or role < bot_top_role:
                ow = target_vc.overwrites_for(role)
                ow.connect = True
                ow.speak = False
                ow.use_voice_activation = False
                try:
                    await target_vc.set_permissions(role, overwrite=ow)
                except discord.Forbidden:
                    pass

        for member in ctx.guild.members:
            if member.bot:
                await target_vc.set_permissions(member, view_channel=True, connect=True, speak=True)

        if target_vc.id not in cfg["listen_only_vcs"]:
            cfg["listen_only_vcs"].append(target_vc.id)
            update_guild_config(ctx.guild.id, cfg)
        log_event(ctx.guild.name, "LISTEN-VC", f"Set #{target_vc.name} to Listen-Only VC [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🎧 Set {target_vc.mention} to **Listen-Only VC**.")

    @commands.hybrid_command(name="mediachannel", description="Toggle Media-Only filter on a text channel")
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

    @commands.hybrid_command(name="slowmode", description="Set slowmode delay in seconds on a channel")
    @ember_perm("slowmode", console_only=False)
    async def slowmode(self, ctx: commands.Context, seconds: int, channel: discord.TextChannel | None = None):
        target = channel or ctx.channel
        clamped = max(0, min(seconds, 21600))
        await target.edit(slowmode_delay=clamped)
        log_event(ctx.guild.name, "SLOWMODE", f"Set slowmode {clamped}s in #{target.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"⏱️ Set slowmode in {target.mention} to **{clamped} second(s)**.")

async def setup(bot: commands.Bot):
    await bot.add_cog(ChannelToolsCog(bot))
