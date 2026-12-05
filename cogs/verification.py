import asyncio
import discord
from discord import app_commands
from discord.ext import commands
from utils import get_guild_config, update_guild_config, is_console_channel, log_event

class TicketControlView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="✅ Approve & Verify", style=discord.ButtonStyle.success, custom_id="ember_approve_ticket")
    async def approve_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        cfg = get_guild_config(interaction.guild.id)
        staff_role_ids = cfg.get("staff_role_ids", [])
        verified_role_id = cfg["roles"].get("verified")
        applicant_role_id = cfg["roles"].get("applicant")

        topic = interaction.channel.topic or ""
        if not topic.startswith("applicant:"):
            await interaction.response.send_message("⚠️ Could not identify the applicant for this ticket.", ephemeral=True)
            return

        applicant_id = int(topic.split(":")[1])

        if interaction.user.id == applicant_id:
            await interaction.response.send_message(
                "❌ Nice try! You cannot approve your own verification ticket.",
                ephemeral=True
            )
            return

        is_owner = interaction.user.id == interaction.guild.owner_id
        user_role_ids = {r.id for r in interaction.user.roles}
        has_staff_role = bool(user_role_ids.intersection(set(staff_role_ids)))

        if not (is_owner or has_staff_role):
            await interaction.response.send_message(
                "❌ Only authorized staff can approve verifications.",
                ephemeral=True
            )
            return

        applicant = interaction.guild.get_member(applicant_id)
        verified_role = interaction.guild.get_role(verified_role_id) if verified_role_id else None
        applicant_role = interaction.guild.get_role(applicant_role_id) if applicant_role_id else None

        if applicant and verified_role:
            await applicant.add_roles(verified_role, reason=f"Verified by {interaction.user}")
            if applicant_role and applicant_role in applicant.roles:
                await applicant.remove_roles(applicant_role, reason="Verification completed")

            log_event(interaction.guild.name, "VERIFY", f"{applicant} verified by {interaction.user}")
            await interaction.response.send_message(
                f"🔥 **{applicant.mention}** has been verified by {interaction.user.mention} and granted **{verified_role.name}**! Closing ticket in 5 seconds..."
            )
        else:
            await interaction.response.send_message(
                "⚠️ Applicant left the server or Verified Role is not set in `/setrole`. Closing ticket in 5 seconds..."
            )

        await asyncio.sleep(5)
        await interaction.channel.delete(reason="Verification completed")


class VerificationPanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="👋 Say Hi", style=discord.ButtonStyle.primary, custom_id="ember_say_hi")
    async def say_hi_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        cfg = get_guild_config(interaction.guild.id)
        applicant_role_id = cfg["roles"].get("applicant")
        verified_role_id = cfg["roles"].get("verified")
        staff_role_ids = cfg.get("staff_role_ids", [])

        user_role_ids = {r.id for r in interaction.user.roles}

        if verified_role_id and verified_role_id in user_role_ids:
            await interaction.response.send_message("✅ You are already verified!", ephemeral=True)
            return

        if applicant_role_id and applicant_role_id not in user_role_ids:
            await interaction.response.send_message(
                "❌ Only members with the **Applicant** role can open a verification ticket.",
                ephemeral=True
            )
            return

        for ch in interaction.guild.text_channels:
            if ch.topic == f"applicant:{interaction.user.id}":
                await interaction.response.send_message(
                    f"⏳ You already have an active verification ticket: {ch.mention}",
                    ephemeral=True
                )
                return

        overwrites = {
            interaction.guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
            interaction.guild.owner: discord.PermissionOverwrite(view_channel=True, send_messages=True),
            interaction.guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True)
        }

        ping_mentions = []
        for r_id in staff_role_ids:
            role_obj = interaction.guild.get_role(r_id)
            if role_obj:
                overwrites[role_obj] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)
                ping_mentions.append(role_obj.mention)

        channel_name = f"verify-{interaction.user.name}".lower()[:30]
        ticket_channel = await interaction.guild.create_text_channel(
            name=channel_name,
            overwrites=overwrites,
            topic=f"applicant:{interaction.user.id}",
            reason="New Applicant Verification Ticket"
        )

        log_event(interaction.guild.name, "TICKET", f"Opened #{ticket_channel.name} for {interaction.user}")
        await interaction.response.send_message(
            f"🏕️ Your verification ticket is ready: {ticket_channel.mention}",
            ephemeral=True
        )

        staff_pings = " ".join(ping_mentions) if ping_mentions else interaction.guild.owner.mention
        embed = discord.Embed(
            title="🔥 Verification Ticket",
            description=(
                f"Hey {interaction.user.mention}! Welcome to **{interaction.guild.name}**.\n"
                f"Drop your name or who invited you here so our staff can verify you."
            ),
            color=discord.Color.orange()
        )
        await ticket_channel.send(
            content=f"{staff_pings} | {interaction.user.mention}",
            embed=embed,
            view=TicketControlView(),
            allowed_mentions=discord.AllowedMentions(roles=True, users=True)
        )


class Verification(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="setverification", description="Deploy the Say Hi verification panel & set staff approver roles")
    @app_commands.check(is_console_channel)
    async def set_verification(
        self,
        interaction: discord.Interaction,
        staff_role_1: discord.Role,
        staff_role_2: discord.Role = None,
        staff_role_3: discord.Role = None
    ):
        await interaction.response.defer()
        cfg = get_guild_config(interaction.guild.id)
        verify_ch_id = cfg["channels"].get("verification")

        if not verify_ch_id:
            await interaction.followup.send("⚠️ First bind a verification channel using `/setchannel` (`Verification Channel`).")
            return

        channel = interaction.guild.get_channel(verify_ch_id)
        if not channel:
            await interaction.followup.send("⚠️ Saved verification channel no longer exists. Re-run `/setchannel`.")
            return

        staff_roles = [staff_role_1]
        if staff_role_2:
            staff_roles.append(staff_role_2)
        if staff_role_3:
            staff_roles.append(staff_role_3)

        cfg["staff_role_ids"] = [r.id for r in staff_roles]
        update_guild_config(interaction.guild.id, cfg)

        embed = discord.Embed(
            title=f"🔥 Welcome to {interaction.guild.name}!",
            description=(
                "Click the **👋 Say Hi** button below to open a private verification ticket.\n"
                "Introduce yourself briefly and our staff will verify you! 🏕️"
            ),
            color=discord.Color.orange()
        )
        await channel.send(embed=embed, view=VerificationPanelView())

        staff_names = ", ".join([f"`{r.name}`" for r in staff_roles])
        log_event(interaction.guild.name, "SETUP", f"Deployed verification panel in #{channel.name} with approvers: {staff_names}")
        await interaction.followup.send(
            f"✅ Verification panel deployed in {channel.mention}!\n"
            f"• **Ping & Approver Roles:** {staff_names}"
        )

async def setup(bot: commands.Bot):
    bot.add_view(VerificationPanelView())
    bot.add_view(TicketControlView())
    await bot.add_cog(Verification(bot))
