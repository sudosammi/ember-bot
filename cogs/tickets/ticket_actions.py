import asyncio
import discord
from core.database import get_guild_config, update_guild_config
from core.logger import log_event

class TicketControlView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    def _can_handle(self, interaction: discord.Interaction, staff_role_id: int | None) -> bool:
        if interaction.user.guild_permissions.administrator or interaction.user.guild_permissions.manage_roles:
            return True
        if staff_role_id and any(r.id == staff_role_id for r in interaction.user.roles):
            return True
        return False

    @discord.ui.button(label="✅ Approve & Verify", style=discord.ButtonStyle.success, custom_id="ember_v12_ticket_approve")
    async def approve_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        guild = interaction.guild
        cfg = get_guild_config(guild.id)
        ticket_data = cfg.get("active_tickets", {}).get(str(interaction.channel.id))

        if not ticket_data:
            await interaction.response.send_message("⚠️ Ticket record not found in config.", ephemeral=True)
            return

        if not self._can_handle(interaction, ticket_data.get("staff_role_id")):
            await interaction.response.send_message("🔒 Only assigned Staff can approve this ticket.", ephemeral=True)
            return

        if ticket_data.get("type") != "verification":
            await interaction.response.send_message("ℹ️ This is a Support/Query ticket, not a Verification ticket. Use **Close Ticket** when done.", ephemeral=True)
            return

        await interaction.response.defer()
        applicant_id = ticket_data.get("user_id")
        member = guild.get_member(applicant_id) if applicant_id else None

        applicant_role = guild.get_role(cfg["roles"]["applicant"]) if cfg["roles"].get("applicant") else None
        verified_role = guild.get_role(cfg["roles"]["verified"]) if cfg["roles"].get("verified") else None

        if member:
            try:
                if applicant_role and applicant_role in member.roles:
                    await member.remove_roles(applicant_role, reason="Ember Verification Approved")
                if verified_role:
                    await member.add_roles(verified_role, reason="Ember Verification Approved")

                # Disconnect from Verification VC if sitting inside
                ver_vc_id = cfg["channels"].get("verification_vc")
                if ver_vc_id and member.voice and member.voice.channel and member.voice.channel.id == ver_vc_id:
                    try:
                        await member.move_to(None, reason="Verification complete")
                    except discord.Forbidden:
                        pass

                log_event(guild.name, "VERIFY", f"Approved {member} (by {interaction.user})", guild.id)
            except discord.Forbidden:
                await interaction.followup.send("❌ Role hierarchy error! Move Ember's role above Applicant/Verified roles.")
                return

        del cfg["active_tickets"][str(interaction.channel.id)]
        update_guild_config(guild.id, cfg)

        await interaction.followup.send(f"🎉 Approved by {interaction.user.mention}! Closing ticket in 4 seconds...")
        await asyncio.sleep(4)
        try:
            await interaction.channel.delete(reason="Ember Verification Approved")
        except discord.NotFound:
            pass

    @discord.ui.button(label="🔒 Close Ticket", style=discord.ButtonStyle.danger, custom_id="ember_v12_ticket_close")
    async def close_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        guild = interaction.guild
        cfg = get_guild_config(guild.id)
        ticket_data = cfg.get("active_tickets", {}).get(str(interaction.channel.id), {})

        if not self._can_handle(interaction, ticket_data.get("staff_role_id")):
            await interaction.response.send_message("🔒 Only assigned Staff can close this ticket.", ephemeral=True)
            return

        await interaction.response.defer()
        if str(interaction.channel.id) in cfg.get("active_tickets", {}):
            del cfg["active_tickets"][str(interaction.channel.id)]
            update_guild_config(guild.id, cfg)

        log_event(guild.name, "TICKET", f"Closed #{interaction.channel.name} (by {interaction.user})", guild.id)
        await interaction.followup.send("🔒 Closing ticket in 3 seconds...")
        await asyncio.sleep(3)
        try:
            await interaction.channel.delete(reason="Ember Ticket Closed")
        except discord.NotFound:
            pass
