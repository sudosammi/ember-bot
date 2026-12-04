import discord
from discord import app_commands
from discord.ext import commands
from utils import load_config, save_config, is_console_channel

class CustomCommands(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or message.guild is None:
            return

        cfg = load_config()
        prefix = cfg.get("prefix", ".")

        if message.content.startswith(prefix):
            cmd_name = message.content[len(prefix):].strip().split(" ")[0].lower()
            custom_cmds = cfg.get("custom_commands", {})
            if cmd_name in custom_cmds:
                await message.channel.send(custom_cmds[cmd_name])

    @app_commands.command(name="setprefix", description="Change the prefix for custom commands")
    @app_commands.check(is_console_channel)
    async def set_prefix(self, interaction: discord.Interaction, new_prefix: str):
        if len(new_prefix) > 5:
            await interaction.response.send_message("❌ Prefix cannot be longer than 5 characters.", ephemeral=True)
            return
        cfg = load_config()
        cfg["prefix"] = new_prefix
        save_config(cfg)
        await interaction.response.send_message(f"✅ Command prefix updated to `{new_prefix}`")

    @app_commands.command(name="addcmd", description="Create a custom prefix command")
    @app_commands.check(is_console_channel)
    async def add_cmd(self, interaction: discord.Interaction, name: str, response: str):
        cfg = load_config()
        cmd_key = name.lower().lstrip(cfg.get("prefix", "."))
        cfg["custom_commands"][cmd_key] = response
        save_config(cfg)
        await interaction.response.send_message(f"✅ Custom command `{cfg['prefix']}{cmd_key}` added.")

    @app_commands.command(name="delcmd", description="Delete a custom prefix command")
    @app_commands.check(is_console_channel)
    async def del_cmd(self, interaction: discord.Interaction, name: str):
        cfg = load_config()
        cmd_key = name.lower().lstrip(cfg.get("prefix", "."))
        if cmd_key in cfg["custom_commands"]:
            del cfg["custom_commands"][cmd_key]
            save_config(cfg)
            await interaction.response.send_message(f"🗑️ Custom command `{cfg['prefix']}{cmd_key}` deleted.")
        else:
            await interaction.response.send_message(f"❌ Command `{cmd_key}` not found.", ephemeral=True)

    @app_commands.command(name="listcmds", description="List all custom prefix commands")
    @app_commands.check(is_console_channel)
    async def list_cmds(self, interaction: discord.Interaction):
        cfg = load_config()
        cmds = cfg.get("custom_commands", {})
        if not cmds:
            await interaction.response.send_message("📭 No custom commands configured yet.")
            return
        prefix = cfg.get("prefix", ".")
        formatted = "\n".join([f"• `{prefix}{k}`" for k in cmds.keys()])
        await interaction.response.send_message(f"📜 **Active Custom Commands:**\n{formatted}")

async def setup(bot: commands.Bot):
    await bot.add_cog(CustomCommands(bot))
