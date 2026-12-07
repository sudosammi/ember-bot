import discord
from discord.ext import commands, tasks
from core.database import get_guild_config, update_guild_config
from core.checks import ember_perm
from core.logger import log_event

class VoiceKeeperCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.maintain_vc.start()

    def cog_unload(self):
        self.maintain_vc.cancel()

    async def connect_deafened(self, guild: discord.Guild, vc: discord.VoiceChannel):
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
            log_event(guild.name, "VC-ERROR", f"Failed to hold 24/7 VC: {e}", guild.id)

    @tasks.loop(seconds=30)
    async def maintain_vc(self):
        for guild in self.bot.guilds:
            cfg = get_guild_config(guild.id)
            vc_id = cfg.get("verification_vc_id")
            if vc_id:
                vc = guild.get_channel(vc_id)
                if isinstance(vc, discord.VoiceChannel):
                    if guild.voice_client is None or not guild.voice_client.is_connected() or guild.voice_client.channel.id != vc.id:
                        await self.connect_deafened(guild, vc)

    @maintain_vc.before_loop
    async def before_vc_loop(self):
        await self.bot.wait_until_ready()

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="setvc")
    @ember_perm("setvc", console_only=True)
    async def set_vc(self, ctx: commands.Context, vc: discord.VoiceChannel | None = None):
        cfg = get_guild_config(ctx.guild.id)
        if vc is None:
            cfg["verification_vc_id"] = None
            update_guild_config(ctx.guild.id, cfg)
            if ctx.guild.voice_client:
                await ctx.guild.voice_client.disconnect(force=True)
            log_event(ctx.guild.name, "SETUP", "Cleared & disconnected 24/7 VC", ctx.guild.id)
            await ctx.send("✅ Cleared and disconnected 24/7 VC.")
            return

        cfg["verification_vc_id"] = vc.id
        update_guild_config(ctx.guild.id, cfg)
        await self.connect_deafened(ctx.guild, vc)
        log_event(ctx.guild.name, "SETUP", f"Set 24/7 Deafened VC -> #{vc.name}", ctx.guild.id)
        await ctx.send(f"🔊 Ember is now holding {vc.mention} 24/7 (Deafened).")

    @discord.app_commands.default_permissions(administrator=True)
    @commands.hybrid_command(name="vcmanager")
    @ember_perm("vcmanager", console_only=True)
    async def vc_manager(self, ctx: commands.Context, target: discord.Member):
        cfg = get_guild_config(ctx.guild.id)
        vc_id = cfg.get("verification_vc_id")
        if not vc_id:
            await ctx.send("❌ Set a 24/7 VC first using `?setvc #vc`.")
            return
        vc = ctx.guild.get_channel(vc_id)
        if not isinstance(vc, discord.VoiceChannel):
            await ctx.send("❌ Configured VC no longer exists.")
            return

        uid_str = str(target.id)
        if uid_str in cfg["vc_managers"]:
            cfg["vc_managers"].remove(uid_str)
            await vc.set_permissions(target, overwrite=None)
            update_guild_config(ctx.guild.id, cfg)
            await ctx.send(f"🗑️ Removed {target.mention} from **VC Managers**.")
        else:
            cfg["vc_managers"].append(uid_str)
            await vc.set_permissions(target, view_channel=True, connect=True, speak=True, mute_members=True, move_members=True)
            update_guild_config(ctx.guild.id, cfg)
            await ctx.send(f"✅ Added {target.mention} as **VC Manager** in {vc.mention}.")

async def setup(bot: commands.Bot):
    await bot.add_cog(VoiceKeeperCog(bot))
