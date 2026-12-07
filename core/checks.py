import discord
from core.database import get_guild_config

async def is_console_channel(interaction: discord.Interaction) -> bool:
    if interaction.guild is None:
        return False
    cfg = get_guild_config(interaction.guild.id)
    console_id = cfg.get("console_channel_id")

    if not console_id:
        await interaction.response.send_message(
            "⚠️ Ember console is not initialized yet. An administrator must run `.setupember` first.",
            ephemeral=True
        )
        return False

    if interaction.channel_id != console_id:
        await interaction.response.send_message(
            f"🔒 **Access Denied:** Ember commands can only be executed inside <#{console_id}>.",
            ephemeral=True
        )
        return False

    return True

def can_moderate_target(interaction: discord.Interaction, target: discord.Member) -> str | None:
    if target.id == interaction.guild.owner_id:
        return "❌ Cannot moderate the server owner."
    if target.top_role >= interaction.guild.me.top_role:
        return "❌ Cannot moderate this member due to bot role hierarchy."
    if interaction.user.id != interaction.guild.owner_id and target.top_role >= interaction.user.top_role:
        return "❌ You cannot moderate a member with an equal or higher role than yours."
    return None
