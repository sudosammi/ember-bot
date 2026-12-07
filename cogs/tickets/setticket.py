import discord
from discord import app_commands
from discord.ext import commands
from core.database import get_guild_config, update_guild_config
from core.checks import is_console_channel
from core.logger import log_event

class TicketSetupModal(discord.ui.Modal, title="🎫 Configure Ticket Panel Messages"):
    panel_title = discord.ui.TextInput(
        label="Panel Embed Title",
        placeholder="e.g. 🏕️ Campfire Verification",
        max_length=100,
        required=True
    )
    panel_desc = discord.ui.TextInput(
        label="Panel Embed Description (Public Channel)",
        placeholder="Message shown above the button in the public channel...",
        style=discord.TextStyle.paragraph,
        max_length=1000,
        required=True
    )
    welcome_msg = discord.ui.TextInput(
        label="Inside-Ticket Welcome Message (Use {user})",
        placeholder="e.g. Welcome {user}! Say hi so staff can verify you.",
        style=discord.TextStyle.paragraph,
        max_length=1000,
        required=True
    )

    def __init__(self, ticket_type: str, channel: discord.TextChannel, staff_role: discord.Role, button_label: str):
        super().__init__()
        self.ticket_type = ticket_type
        self.channel = channel
        self.staff_role = staff_role
        self.button_label = button_label

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        guild = interaction.guild
        cfg = get_guild_config(guild.id)

        panel_key = f"{self.ticket_type}_{self.channel.id}"
        old_panel = cfg.get("tickets", {}).get(panel_key)
        if old_panel and old_panel.get("msg_id"):
            try:
                old_msg = await self.channel.fetch_message(old_panel["msg_id"])
                await old_msg.delete()
            except (discord.NotFound, discord.HTTPException):
                pass

        view = discord.ui.View(timeout=None)
        style = discord.ButtonStyle.success if self.ticket_type == "verification" else discord.ButtonStyle.primary
        view.add_item(
            discord.ui.Button(
                label=self.button_label[:80],
                style=style,
                custom_id=f"ember_open_ticket:{panel_key}"
            )
        )

        embed = discord.Embed(
            title=self.panel_title.value.strip(),
            description=self.panel_desc.value.strip(),
            color=discord.Color.orange()
        )
        panel_msg = await self.channel.send(embed=embed, view=view)

        cfg["tickets"][panel_key] = {
            "type": self.ticket_type,
            "channel_id": self.channel.id,
            "staff_role_id": self.staff_role.id,
            "button_label": self.button_label[:80],
            "panel_title": self.panel_title.value.strip(),
            "panel_desc": self.panel_desc.value.strip(),
            "welcome_msg": self.welcome_msg.value.strip(),
            "msg_id": panel_msg.id
        }
        update_guild_config(guild.id, cfg)

        log_event(guild.name, "SETUP", f"Deployed '{self.ticket_type}' ticket panel in #{self.channel.name} (Staff: @{self.staff_role.name})", guild.id)
        await interaction.followup.send(f"✅ Deployed **{self.ticket_type.title()}** ticket panel in {self.channel.mention}!", ephemeral=True)

class SetTicketCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="setticket", description="Deploy a custom Verification, Query, or Staff ticket panel")
    @app_commands.describe(
        ticket_type="Choose Verification (auto-role swap) or General Support/Staff ticket",
        channel="Channel where the ticket button will be posted",
        staff_role="Role allowed to see and manage these tickets",
        button_label="Custom text on the button (e.g. 👋 Say Hi to Verify)"
    )
    @app_commands.choices(ticket_type=[
        app_commands.Choice(name="Verification (Approve swaps Applicant -> Verified)", value="verification"),
        app_commands.Choice(name="Ask Query / Support (General ticket)", value="query"),
        app_commands.Choice(name="Staff Application (Private staff ticket)", value="staff")
    ])
    @app_commands.check(is_console_channel)
    async def set_ticket(
        self,
        interaction: discord.Interaction,
        ticket_type: app_commands.Choice[str],
        channel: discord.TextChannel,
        staff_role: discord.Role,
        button_label: str = "🎫 Open Ticket"
    ):
        modal = TicketSetupModal(ticket_type.value, channel, staff_role, button_label)
        await interaction.response.send_modal(modal)

async def setup(bot: commands.Bot):
    await bot.add_cog(SetTicketCog(bot))
