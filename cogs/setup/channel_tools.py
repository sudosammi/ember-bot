import discord
from discord.ext import commands
from core.database import get_guild_config, update_guild_config
from core.checks import ember_perm
from core.logger import log_event

class ChannelToolsCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _apply_channel_lock(self, guild: discord.Guild, target: discord.TextChannel, cfg: dict, reason: str):
        whitelisted_ids = set(cfg.get("channel_wl", {}).get(str(target.id), []))
        bot_top_role = guild.me.top_role
        overwrites = dict(target.overwrites)

        for role in guild.roles:
            if role.id in whitelisted_ids:
                continue
            if role.is_default() or role < bot_top_role:
                ow = overwrites.get(role, discord.PermissionOverwrite())
                ow.send_messages = False
                ow.create_public_threads = False
                ow.create_private_threads = False
                ow.send_messages_in_threads = False
                overwrites[role] = ow

        # Ensure all ?bypassember users stay whitelisted in locked text channels
        for uid in cfg.get("ember_bypass", []):
            member = guild.get_member(uid)
            if member:
                ow = overwrites.get(member, discord.PermissionOverwrite())
                ow.view_channel = True
                ow.send_messages = True
                ow.read_message_history = True
                overwrites[member] = ow

        await target.edit(overwrites=overwrites, reason=reason)
        if target.id not in cfg["locked_channels"]:
            cfg["locked_channels"].append(target.id)

    async def _apply_channel_unlock(self, guild: discord.Guild, target: discord.TextChannel, cfg: dict, reason: str):
        bot_top_role = guild.me.top_role
        overwrites = dict(target.overwrites)
        for role in guild.roles:
            if role.is_default() or role < bot_top_role:
                if role in overwrites:
                    ow = overwrites[role]
                    ow.send_messages = None
                    ow.create_public_threads = None
                    ow.create_private_threads = None
                    ow.send_messages_in_threads = None
                    if ow.is_empty():
                        del overwrites[role]
                    else:
                        overwrites[role] = ow
        await target.edit(overwrites=overwrites, reason=reason)
        if target.id in cfg["locked_channels"]:
            cfg["locked_channels"].remove(target.id)

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="lock", aliases=["lockchannel"], description="Lock channel for @everyone & all roles below Ember")
    @ember_perm("lock", console_only=False)
    async def lock_channel(self, ctx: commands.Context, channel: discord.TextChannel | None = None):
        if ctx.interaction:
            await ctx.defer()
        target = channel or ctx.channel
        cfg = get_guild_config(ctx.guild.id)
        await self._apply_channel_lock(ctx.guild, target, cfg, f"Locked by {ctx.author}")
        update_guild_config(ctx.guild.id, cfg)
        log_event(ctx.guild.name, "LOCK", f"Locked #{target.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send("🔒 Chat locked.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="unlock", aliases=["unlockchannel"], description="Unlock channel for @everyone & roles below Ember")
    @ember_perm("unlock", console_only=False)
    async def unlock_channel(self, ctx: commands.Context, channel: discord.TextChannel | None = None):
        if ctx.interaction:
            await ctx.defer()
        target = channel or ctx.channel
        cfg = get_guild_config(ctx.guild.id)
        await self._apply_channel_unlock(ctx.guild, target, cfg, f"Unlocked by {ctx.author}")
        update_guild_config(ctx.guild.id, cfg)
        log_event(ctx.guild.name, "UNLOCK", f"Unlocked #{target.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send("🔓 Chat unlocked.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="lockdown", description="Emergency lock ALL public text channels across the server")
    @ember_perm("lockdown", console_only=False)
    async def server_lockdown(self, ctx: commands.Context):
        if ctx.interaction:
            await ctx.defer()
        cfg = get_guild_config(ctx.guild.id)
        skip_ids = {cfg.get("console_channel_id"), cfg.get("log_channel_id")}
        active_ticket_ids = {int(cid) for cid in cfg.get("active_tickets", {}).keys()}

        locked_count = 0
        for ch in ctx.guild.text_channels:
            if ch.id in skip_ids or ch.id in active_ticket_ids:
                continue
            try:
                await self._apply_channel_lock(ctx.guild, ch, cfg, f"Server Lockdown by {ctx.author}")
                locked_count += 1
            except discord.Forbidden:
                pass

        update_guild_config(ctx.guild.id, cfg)
        log_event(ctx.guild.name, "LOCKDOWN", f"Locked {locked_count} channels [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🚨 **Server Lockdown Active!** Locked `{locked_count}` text channels.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="unlockdown", description="Lift server-wide lockdown and unlock channels")
    @ember_perm("unlockdown", console_only=False)
    async def server_unlockdown(self, ctx: commands.Context):
        if ctx.interaction:
            await ctx.defer()
        cfg = get_guild_config(ctx.guild.id)
        skip_ids = {cfg.get("console_channel_id"), cfg.get("log_channel_id")}
        active_ticket_ids = {int(cid) for cid in cfg.get("active_tickets", {}).keys()}

        unlocked_count = 0
        for ch in ctx.guild.text_channels:
            if ch.id in skip_ids or ch.id in active_ticket_ids:
                continue
            if ch.id in cfg.get("locked_channels", []):
                try:
                    await self._apply_channel_unlock(ctx.guild, ch, cfg, f"Server Unlockdown by {ctx.author}")
                    unlocked_count += 1
                except discord.Forbidden:
                    pass

        update_guild_config(ctx.guild.id, cfg)
        log_event(ctx.guild.name, "UNLOCKDOWN", f"Unlocked {unlocked_count} channels [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"✅ **Server Lockdown Lifted!** Unlocked `{unlocked_count}` text channels.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="lockvc", description="Lock Voice Channel for @everyone & roles below Ember")
    @ember_perm("lockvc", console_only=False)
    async def lock_vc(self, ctx: commands.Context, vc: discord.VoiceChannel | None = None):
        target_vc = vc or (ctx.author.voice.channel if ctx.author.voice else None)
        if not isinstance(target_vc, discord.VoiceChannel):
            await ctx.send("❌ Mention a VC or join one first.")
            return
        if ctx.interaction:
            await ctx.defer()

        cfg = get_guild_config(ctx.guild.id)
        whitelisted_ids = set(cfg.get("channel_wl", {}).get(str(target_vc.id), []))
        bot_top_role = ctx.guild.me.top_role

        overwrites = dict(target_vc.overwrites)
        for role in ctx.guild.roles:
            if role.id in whitelisted_ids:
                continue
            if role.is_default() or role < bot_top_role:
                ow = overwrites.get(role, discord.PermissionOverwrite())
                ow.connect = False
                ow.speak = False
                overwrites[role] = ow

        for uid in cfg.get("ember_bypass", []):
            member = ctx.guild.get_member(uid)
            if member:
                ow = overwrites.get(member, discord.PermissionOverwrite())
                ow.view_channel = True
                ow.connect = True
                ow.speak = True
                overwrites[member] = ow

        await target_vc.edit(overwrites=overwrites, reason=f"VC Locked by {ctx.author}")

        if target_vc.id not in cfg["locked_vcs"]:
            cfg["locked_vcs"].append(target_vc.id)
            update_guild_config(ctx.guild.id, cfg)

        log_event(ctx.guild.name, "LOCK-VC", f"Locked VC #{target_vc.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send("🔒 Voice channel locked.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="unlockvc", description="Unlock Voice Channel")
    @ember_perm("unlockvc", console_only=False)
    async def unlock_vc(self, ctx: commands.Context, vc: discord.VoiceChannel | None = None):
        target_vc = vc or (ctx.author.voice.channel if ctx.author.voice else None)
        if not isinstance(target_vc, discord.VoiceChannel):
            await ctx.send("❌ Mention a VC or join one first.")
            return
        if ctx.interaction:
            await ctx.defer()

        cfg = get_guild_config(ctx.guild.id)
        bot_top_role = ctx.guild.me.top_role

        overwrites = dict(target_vc.overwrites)
        for role in ctx.guild.roles:
            if role.is_default() or role < bot_top_role:
                if role in overwrites:
                    ow = overwrites[role]
                    ow.connect = None
                    ow.speak = None
                    if ow.is_empty():
                        del overwrites[role]
                    else:
                        overwrites[role] = ow

        await target_vc.edit(overwrites=overwrites, reason=f"VC Unlocked by {ctx.author}")

        if target_vc.id in cfg["locked_vcs"]:
            cfg["locked_vcs"].remove(target_vc.id)
            update_guild_config(ctx.guild.id, cfg)

        log_event(ctx.guild.name, "UNLOCK-VC", f"Unlocked VC #{target_vc.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send("🔓 Voice channel unlocked.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="wlchannel", description="Whitelist a role in a locked text or voice channel")
    @ember_perm("wlchannel", console_only=False)
    async def wl_channel(self, ctx: commands.Context, role: discord.Role, channel: discord.TextChannel | None = None, vc: discord.VoiceChannel | None = None):
        if ctx.interaction:
            await ctx.defer()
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
        await ctx.send(f"✅ Role **{role.name}** whitelisted in channel.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="unwlchannel", description="Remove a role's whitelist override from a channel or VC")
    @ember_perm("unwlchannel", console_only=False)
    async def unwl_channel(self, ctx: commands.Context, role: discord.Role, channel: discord.TextChannel | None = None, vc: discord.VoiceChannel | None = None):
        if ctx.interaction:
            await ctx.defer()
        target = vc or channel or ctx.channel
        cfg = get_guild_config(ctx.guild.id)
        wl_list = cfg.get("channel_wl", {}).get(str(target.id), [])
        if role.id in wl_list:
            wl_list.remove(role.id)
            update_guild_config(ctx.guild.id, cfg)

        await target.set_permissions(role, overwrite=None)
        log_event(ctx.guild.name, "UNWL-CHANNEL", f"Removed @{role.name} from #{target.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"🗑️ Role **{role.name}** removed from channel whitelist.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="setonlylistenvc", description="Mute all humans in a VC so only bots/whitelisted roles speak")
    @ember_perm("setonlylistenvc", console_only=False)
    async def set_only_listen_vc(self, ctx: commands.Context, vc: discord.VoiceChannel | None = None):
        target_vc = vc or (ctx.author.voice.channel if ctx.author.voice else None)
        if not isinstance(target_vc, discord.VoiceChannel):
            await ctx.send("❌ Mention a VC or join one first.")
            return
        if ctx.interaction:
            await ctx.defer()

        cfg = get_guild_config(ctx.guild.id)
        whitelisted_ids = set(cfg.get("channel_wl", {}).get(str(target_vc.id), []))
        bot_top_role = ctx.guild.me.top_role

        overwrites = dict(target_vc.overwrites)
        for role in ctx.guild.roles:
            if role.id in whitelisted_ids:
                continue
            if role.is_default() or role < bot_top_role:
                ow = overwrites.get(role, discord.PermissionOverwrite())
                ow.connect = True
                ow.speak = False
                ow.use_voice_activation = False
                overwrites[role] = ow

        for member in ctx.guild.members:
            if member.bot or member.id in cfg.get("ember_bypass", []):
                ow = overwrites.get(member, discord.PermissionOverwrite())
                ow.view_channel = True
                ow.connect = True
                ow.speak = True
                overwrites[member] = ow

        await target_vc.edit(overwrites=overwrites, reason=f"Listen-only VC set by {ctx.author}")

        if target_vc.id not in cfg["listen_only_vcs"]:
            cfg["listen_only_vcs"].append(target_vc.id)
            update_guild_config(ctx.guild.id, cfg)
        log_event(ctx.guild.name, "LISTEN-VC", f"Set #{target_vc.name} to Listen-Only VC [by {ctx.author}]", ctx.guild.id)
        await ctx.send("🎧 Listen-only VC enabled.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="mediachannel", description="Toggle Media-Only filter on a text channel")
    @ember_perm("mediachannel", console_only=False)
    async def media_channel(self, ctx: commands.Context, channel: discord.TextChannel | None = None):
        target = channel or ctx.channel
        cfg = get_guild_config(ctx.guild.id)
        if target.id in cfg["media_channels"]:
            cfg["media_channels"].remove(target.id)
            update_guild_config(ctx.guild.id, cfg)
            await ctx.send("✅ Media-only mode disabled.")
        else:
            cfg["media_channels"].append(target.id)
            update_guild_config(ctx.guild.id, cfg)
            await ctx.send("🖼️ Media-only mode enabled.")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="slowmode", description="Set slowmode delay in seconds on a channel")
    @ember_perm("slowmode", console_only=False)
    async def slowmode(self, ctx: commands.Context, seconds: int, channel: discord.TextChannel | None = None):
        target = channel or ctx.channel
        clamped = max(0, min(seconds, 21600))
        await target.edit(slowmode_delay=clamped)
        log_event(ctx.guild.name, "SLOWMODE", f"Set slowmode {clamped}s in #{target.name} [by {ctx.author}]", ctx.guild.id)
        await ctx.send(f"⏱️ Slowmode set to {clamped}s.")

async def setup(bot: commands.Bot):
    await bot.add_cog(ChannelToolsCog(bot))
