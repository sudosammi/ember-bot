import discord
from discord import app_commands
from discord.ext import commands, tasks
from core.database import get_guild_config, update_guild_config
from core.checks import is_console_channel
from core.logger import log_event

class VoiceKeeperCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.maintain_verification_vc.start()

    def cog_unload(self):
        self.maintain_verification_vc.cancel()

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
                        await self.connect_deafened(guild, vc)

    @maintain_verification_vc.before_loop
    async def before_vc_loop(self):
        await self.bot.wait_until_ready()

    @app_commands.command(name="vcmanager", description="Add or remove a human/bot manager in Verification VC")
    @app_commands.describe(action="Add or remove VC manager access", target="Human member or Bot")
    @app_commands.choices(action=[
        app_commands.Choice(name="Add Manager", value="add"),
        app_commands.Choice(name="Remove Manager", value="remove")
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
            await vc.set_permissions(target, view_channel=True, connect=True, speak=True, mute_members=True, move_members=True)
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

async def setup(bot: commands.Bot):
    await bot.add_cog(VoiceKeeperCog(bot))
