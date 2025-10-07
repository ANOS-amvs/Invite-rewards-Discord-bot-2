import discord
from discord.ext import commands
from discord import app_commands
import json
import os
from datetime import datetime

intents = discord.Intents.default()
intents.members = True
intents.invites = True
intents.guilds = True
intents.message_content = True

bot = commands.Bot(command_prefix='!', intents=intents)

invites = {}
user_invites = {}
role_rewards = {}
channel_config = {}

INVITE_DATA_FILE = 'invite_data.json'
REWARDS_DATA_FILE = 'rewards_data.json'
CHANNEL_CONFIG_FILE = 'channel_config.json'

DEFAULT_ROLE_THRESHOLDS = [
    {"count": 1, "role_name": "Inviter"},
    {"count": 5, "role_name": "Recruiter"},
    {"count": 10, "role_name": "Ambassador"},
    {"count": 25, "role_name": "Elite Recruiter"},
    {"count": 50, "role_name": "Legendary Inviter"}
]

def load_invite_data():
    global user_invites
    if os.path.exists(INVITE_DATA_FILE):
        with open(INVITE_DATA_FILE, 'r') as f:
            user_invites = json.load(f)
    else:
        user_invites = {}

def save_invite_data():
    with open(INVITE_DATA_FILE, 'w') as f:
        json.dump(user_invites, f, indent=2)

def load_rewards():
    global role_rewards
    if os.path.exists(REWARDS_DATA_FILE):
        with open(REWARDS_DATA_FILE, 'r') as f:
            role_rewards = json.load(f)
    else:
        role_rewards = {}

def save_rewards():
    with open(REWARDS_DATA_FILE, 'w') as f:
        json.dump(role_rewards, f, indent=2)

def load_channel_config():
    global channel_config
    if os.path.exists(CHANNEL_CONFIG_FILE):
        with open(CHANNEL_CONFIG_FILE, 'r') as f:
            channel_config = json.load(f)
    else:
        channel_config = {}

def save_channel_config():
    with open(CHANNEL_CONFIG_FILE, 'w') as f:
        json.dump(channel_config, f, indent=2)

def get_guild_rewards(guild_id):
    guild_id_str = str(guild_id)
    if guild_id_str not in role_rewards or not role_rewards[guild_id_str]:
        return DEFAULT_ROLE_THRESHOLDS.copy()
    
    rewards = []
    for role_id, threshold in role_rewards[guild_id_str].items():
        rewards.append({
            "count": threshold["count"],
            "role_id": role_id,
            "role_name": threshold["role_name"]
        })
    return sorted(rewards, key=lambda x: x["count"])

async def update_invites(guild):
    try:
        guild_invites = await guild.invites()
        invites[guild.id] = {invite.code: invite for invite in guild_invites}
    except discord.Forbidden:
        print(f"Warning: Missing permissions to view invites in {guild.name}. Bot needs 'Manage Server' permission.")
        invites[guild.id] = {}

def get_user_invite_count(guild_id, user_id):
    guild_id_str = str(guild_id)
    user_id_str = str(user_id)
    
    if guild_id_str not in user_invites:
        return 0
    
    if user_id_str not in user_invites[guild_id_str]:
        return 0
    
    return user_invites[guild_id_str][user_id_str]["count"]

def increment_user_invites(guild_id, user_id):
    guild_id_str = str(guild_id)
    user_id_str = str(user_id)
    
    if guild_id_str not in user_invites:
        user_invites[guild_id_str] = {}
    
    if user_id_str not in user_invites[guild_id_str]:
        user_invites[guild_id_str][user_id_str] = {"count": 0, "invited_users": []}
    
    user_invites[guild_id_str][user_id_str]["count"] += 1
    save_invite_data()
    
    return user_invites[guild_id_str][user_id_str]["count"]

async def assign_roles(member, invite_count):
    guild = member.guild
    guild_rewards = get_guild_rewards(guild.id)
    
    appropriate_role = None
    for threshold in sorted(guild_rewards, key=lambda x: x["count"], reverse=True):
        if invite_count >= threshold["count"]:
            appropriate_role = threshold
            break
    
    all_invite_roles = []
    for threshold in guild_rewards:
        if "role_id" in threshold:
            role = guild.get_role(int(threshold["role_id"]))
        else:
            role = discord.utils.get(guild.roles, name=threshold["role_name"])
        if role:
            all_invite_roles.append(role)
    
    roles_to_remove = []
    for role in all_invite_roles:
        if role in member.roles:
            if appropriate_role is None:
                roles_to_remove.append(role)
            elif "role_id" in appropriate_role:
                if role.id != int(appropriate_role["role_id"]):
                    roles_to_remove.append(role)
            elif role.name != appropriate_role["role_name"]:
                roles_to_remove.append(role)
    
    if roles_to_remove:
        await member.remove_roles(*roles_to_remove)
        print(f"Removed roles {[r.name for r in roles_to_remove]} from {member.name}")
    
    if appropriate_role:
        if "role_id" in appropriate_role:
            role = guild.get_role(int(appropriate_role["role_id"]))
        else:
            role = discord.utils.get(guild.roles, name=appropriate_role["role_name"])
        if role and role not in member.roles:
            await member.add_roles(role)
            print(f"Assigned role {appropriate_role.get('role_name', role.name)} to {member.name}")

@bot.event
async def on_ready():
    print(f'{bot.user} is now online!')
    print(f'Bot is in {len(bot.guilds)} guild(s)')
    
    load_invite_data()
    load_rewards()
    load_channel_config()
    
    for guild in bot.guilds:
        await update_invites(guild)
    
    try:
        synced = await bot.tree.sync()
        print(f'Synced {len(synced)} slash commands')
    except Exception as e:
        print(f'Error syncing commands: {e}')
    
    print('Invite tracking initialized!')

@bot.event
async def on_invite_create(invite):
    await update_invites(invite.guild)

@bot.event
async def on_invite_delete(invite):
    await update_invites(invite.guild)

@bot.event
async def on_member_join(member):
    guild = member.guild
    
    try:
        new_invites = await guild.invites()
    except discord.Forbidden:
        print(f"Warning: Cannot track invite for {member} - missing permissions to view invites in {guild.name}")
        return
    
    if guild.id in invites:
        old_invites = invites[guild.id]
        
        for new_invite in new_invites:
            if new_invite.code in old_invites:
                old_invite = old_invites[new_invite.code]
                
                if new_invite.uses > old_invite.uses:
                    inviter = new_invite.inviter
                    
                    invite_count = increment_user_invites(guild.id, inviter.id)
                    
                    guild_id_str = str(guild.id)
                    inviter_id_str = str(inviter.id)
                    user_invites[guild_id_str][inviter_id_str]["invited_users"].append({
                        "user_id": str(member.id),
                        "username": str(member),
                        "joined_at": datetime.now().isoformat()
                    })
                    save_invite_data()
                    
                    inviter_member = guild.get_member(inviter.id)
                    if inviter_member:
                        await assign_roles(inviter_member, invite_count)
                    
                    guild_id_str = str(guild.id)
                    
                    invite_log_channel = None
                    welcome_channel = None
                    
                    if guild_id_str in channel_config:
                        if "invite_log_channel" in channel_config[guild_id_str]:
                            invite_log_channel = bot.get_channel(int(channel_config[guild_id_str]["invite_log_channel"]))
                        if "welcome_channel" in channel_config[guild_id_str]:
                            welcome_channel = bot.get_channel(int(channel_config[guild_id_str]["welcome_channel"]))
                    
                    if invite_log_channel:
                        log_embed = discord.Embed(
                            title="📊 Invite Log",
                            description=f"{inviter.mention} invited {member.mention}",
                            color=discord.Color.blue(),
                            timestamp=datetime.now()
                        )
                        log_embed.add_field(name="New Member", value=f"{member.mention} ({member.name})", inline=True)
                        log_embed.add_field(name="Inviter", value=f"{inviter.mention} ({inviter.name})", inline=True)
                        log_embed.add_field(name="Total Invites", value=str(invite_count), inline=True)
                        log_embed.set_thumbnail(url=member.display_avatar.url)
                        log_embed.set_footer(text=f"Member ID: {member.id}")
                        try:
                            await invite_log_channel.send(embed=log_embed)
                        except discord.Forbidden:
                            print(f"Warning: Missing permissions to send messages to invite log channel in {guild.name}")
                        except Exception as e:
                            print(f"Error sending invite log: {e}")
                    
                    if welcome_channel:
                        custom_message = None
                        if guild_id_str in channel_config and "custom_welcome_message" in channel_config[guild_id_str]:
                            custom_message = channel_config[guild_id_str]["custom_welcome_message"]
                            custom_message = custom_message.replace("{user}", member.mention)
                            custom_message = custom_message.replace("{server}", guild.name)
                            custom_message = custom_message.replace("{inviter}", inviter.mention)
                            custom_message = custom_message.replace("{invite_count}", str(invite_count))
                        
                        if custom_message:
                            welcome_embed = discord.Embed(
                                description=custom_message,
                                color=discord.Color.green()
                            )
                            welcome_embed.set_thumbnail(url=member.display_avatar.url)
                        else:
                            welcome_embed = discord.Embed(
                                title="Welcome!",
                                description=f"{member.mention} just joined the server!",
                                color=discord.Color.green()
                            )
                            welcome_embed.add_field(name="Invited by", value=inviter.mention, inline=True)
                            welcome_embed.add_field(name="Total Invites", value=str(invite_count), inline=True)
                            welcome_embed.set_thumbnail(url=member.display_avatar.url)
                        
                        try:
                            await welcome_channel.send(embed=welcome_embed)
                        except discord.Forbidden:
                            print(f"Warning: Missing permissions to send messages to welcome channel in {guild.name}")
                        except Exception as e:
                            print(f"Error sending welcome message: {e}")
                    
                    break
    
    await update_invites(guild)

@bot.event
async def on_member_remove(member):
    guild = member.guild
    guild_id_str = str(guild.id)
    
    if guild_id_str in user_invites:
        for inviter_id, data in user_invites[guild_id_str].items():
            user_to_remove = None
            for invited_user in data["invited_users"]:
                if invited_user["user_id"] == str(member.id):
                    user_to_remove = invited_user
                    break
            
            if user_to_remove:
                data["count"] -= 1
                data["invited_users"].remove(user_to_remove)
                save_invite_data()
                
                inviter_member = guild.get_member(int(inviter_id))
                if inviter_member:
                    await assign_roles(inviter_member, data["count"])
                
                invite_log_channel = None
                if guild_id_str in channel_config and "invite_log_channel" in channel_config[guild_id_str]:
                    invite_log_channel = bot.get_channel(int(channel_config[guild_id_str]["invite_log_channel"]))
                
                if invite_log_channel:
                    embed = discord.Embed(
                        title="📉 Member Left",
                        description=f"{member} left the server",
                        color=discord.Color.red(),
                        timestamp=datetime.now()
                    )
                    embed.add_field(name="Inviter", value=f"<@{inviter_id}>", inline=True)
                    embed.add_field(name="Updated Invites", value=str(data["count"]), inline=True)
                    embed.set_footer(text=f"Member ID: {member.id}")
                    try:
                        await invite_log_channel.send(embed=embed)
                    except discord.Forbidden:
                        print(f"Warning: Missing permissions to send messages to invite log channel in {guild.name}")
                    except Exception as e:
                        print(f"Error sending member left log: {e}")
                
                break

@bot.command(name='invites')
async def check_invites(ctx, member: discord.Member | None = None):
    target_member = member if member is not None else ctx.author
    
    invite_count = get_user_invite_count(ctx.guild.id, target_member.id)
    
    embed = discord.Embed(
        title=f"Invite Stats for {target_member.display_name}",
        color=discord.Color.blue()
    )
    embed.add_field(name="Total Invites", value=str(invite_count), inline=False)
    
    guild_id_str = str(ctx.guild.id)
    member_id_str = str(target_member.id)
    
    if guild_id_str in user_invites and member_id_str in user_invites[guild_id_str]:
        invited_users = user_invites[guild_id_str][member_id_str]["invited_users"]
        if invited_users:
            users_list = "\n".join([f"• {u['username']}" for u in invited_users[:10]])
            if len(invited_users) > 10:
                users_list += f"\n...and {len(invited_users) - 10} more"
            embed.add_field(name="Invited Users", value=users_list, inline=False)
    
    await ctx.send(embed=embed)

@bot.command(name='leaderboard')
async def leaderboard(ctx):
    guild_id_str = str(ctx.guild.id)
    
    if guild_id_str not in user_invites or not user_invites[guild_id_str]:
        embed = discord.Embed(
            title="Leaderboard",
            description="No invite data available yet!",
            color=discord.Color.orange()
        )
        await ctx.send(embed=embed)
        return
    
    sorted_users = sorted(
        user_invites[guild_id_str].items(),
        key=lambda x: x[1]["count"],
        reverse=True
    )[:10]
    
    embed = discord.Embed(
        title="🏆 Top Inviters Leaderboard",
        color=discord.Color.gold()
    )
    
    leaderboard_text = ""
    medals = ["🥇", "🥈", "🥉"]
    for i, (user_id, data) in enumerate(sorted_users, 1):
        member = ctx.guild.get_member(int(user_id))
        name = member.display_name if member else f"User {user_id}"
        medal = medals[i-1] if i <= 3 else f"**{i}.**"
        leaderboard_text += f"{medal} {name} - **{data['count']}** invites\n"
    
    embed.description = leaderboard_text or "No data available"
    await ctx.send(embed=embed)

@bot.command(name='setroles')
@commands.has_permissions(administrator=True)
async def set_roles(ctx):
    guild = ctx.guild
    created_roles = []
    
    for threshold in DEFAULT_ROLE_THRESHOLDS:
        role = discord.utils.get(guild.roles, name=threshold["role_name"])
        if not role:
            role = await guild.create_role(name=threshold["role_name"], mentionable=True)
            created_roles.append(threshold["role_name"])
    
    embed = discord.Embed(
        title="Role Setup",
        color=discord.Color.blue()
    )
    
    if created_roles:
        embed.description = f"Created roles: {', '.join(created_roles)}"
    else:
        embed.description = "All default roles already exist!"
    
    await ctx.send(embed=embed)

@bot.command(name='updateall')
@commands.has_permissions(administrator=True)
async def update_all_roles(ctx):
    guild = ctx.guild
    guild_id_str = str(guild.id)
    
    if guild_id_str not in user_invites:
        embed = discord.Embed(
            title="Update Roles",
            description="No invite data available!",
            color=discord.Color.red()
        )
        await ctx.send(embed=embed)
        return
    
    updated = 0
    for user_id, data in user_invites[guild_id_str].items():
        member = guild.get_member(int(user_id))
        if member:
            await assign_roles(member, data["count"])
            updated += 1
    
    embed = discord.Embed(
        title="Update Complete",
        description=f"Updated roles for {updated} members!",
        color=discord.Color.green()
    )
    await ctx.send(embed=embed)

@bot.command(name='addreward')
@commands.has_permissions(administrator=True)
async def add_reward(ctx, invites: int, role: discord.Role):
    guild_id_str = str(ctx.guild.id)
    role_id_str = str(role.id)
    
    if guild_id_str not in role_rewards:
        role_rewards[guild_id_str] = {}
    
    role_rewards[guild_id_str][role_id_str] = {
        "count": invites,
        "role_name": role.name
    }
    save_rewards()
    
    embed = discord.Embed(
        title="Reward Added",
        description=f"Successfully added reward!",
        color=discord.Color.green()
    )
    embed.add_field(name="Role", value=role.mention, inline=True)
    embed.add_field(name="Required Invites", value=str(invites), inline=True)
    await ctx.send(embed=embed)

@bot.command(name='removereward')
@commands.has_permissions(administrator=True)
async def remove_reward(ctx, role: discord.Role):
    guild_id_str = str(ctx.guild.id)
    role_id_str = str(role.id)
    
    if guild_id_str in role_rewards and role_id_str in role_rewards[guild_id_str]:
        del role_rewards[guild_id_str][role_id_str]
        save_rewards()
        
        embed = discord.Embed(
            title="Reward Removed",
            description=f"Successfully removed {role.mention} from rewards!",
            color=discord.Color.green()
        )
        await ctx.send(embed=embed)
    else:
        embed = discord.Embed(
            title="Error",
            description=f"{role.mention} is not in the rewards list!",
            color=discord.Color.red()
        )
        await ctx.send(embed=embed)

@bot.command(name='listrewards')
@commands.has_permissions(administrator=True)
async def list_rewards(ctx):
    guild_rewards = get_guild_rewards(ctx.guild.id)
    
    embed = discord.Embed(
        title="Invite Rewards",
        color=discord.Color.purple()
    )
    
    if not guild_rewards:
        embed.description = "No rewards configured!"
    else:
        rewards_text = ""
        for reward in guild_rewards:
            if "role_id" in reward:
                role = ctx.guild.get_role(int(reward["role_id"]))
                role_mention = role.mention if role else reward["role_name"]
            else:
                role_mention = reward["role_name"]
            rewards_text += f"**{reward['count']}** invites → {role_mention}\n"
        embed.description = rewards_text
    
    await ctx.send(embed=embed)

@bot.command(name='clearrewards')
@commands.has_permissions(administrator=True)
async def clear_rewards(ctx):
    guild_id_str = str(ctx.guild.id)
    
    if guild_id_str in role_rewards:
        role_rewards[guild_id_str] = {}
        save_rewards()
        
        embed = discord.Embed(
            title="Rewards Cleared",
            description="All custom rewards have been removed! The bot will use default rewards.",
            color=discord.Color.orange()
        )
        await ctx.send(embed=embed)
    else:
        embed = discord.Embed(
            title="No Custom Rewards",
            description="No custom rewards to clear! The bot is using default rewards.",
            color=discord.Color.blue()
        )
        await ctx.send(embed=embed)

@bot.command(name='setinvitelog')
@commands.has_permissions(administrator=True)
async def set_invite_log(ctx, channel: discord.TextChannel):
    guild_id_str = str(ctx.guild.id)
    
    if guild_id_str not in channel_config:
        channel_config[guild_id_str] = {}
    
    channel_config[guild_id_str]["invite_log_channel"] = str(channel.id)
    save_channel_config()
    
    embed = discord.Embed(
        title="✅ Invite Log Channel Set",
        description=f"Invite logs will now be sent to {channel.mention}",
        color=discord.Color.green()
    )
    await ctx.send(embed=embed)

@bot.command(name='setwelcome')
@commands.has_permissions(administrator=True)
async def set_welcome_channel(ctx, channel: discord.TextChannel):
    guild_id_str = str(ctx.guild.id)
    
    if guild_id_str not in channel_config:
        channel_config[guild_id_str] = {}
    
    channel_config[guild_id_str]["welcome_channel"] = str(channel.id)
    save_channel_config()
    
    embed = discord.Embed(
        title="✅ Welcome Channel Set",
        description=f"Welcome messages will now be sent to {channel.mention}",
        color=discord.Color.green()
    )
    await ctx.send(embed=embed)

@bot.command(name='channelconfig')
@commands.has_permissions(administrator=True)
async def view_channel_config(ctx):
    guild_id_str = str(ctx.guild.id)
    
    embed = discord.Embed(
        title="📋 Channel Configuration",
        color=discord.Color.blue()
    )
    
    if guild_id_str in channel_config:
        if "invite_log_channel" in channel_config[guild_id_str]:
            invite_log_ch = bot.get_channel(int(channel_config[guild_id_str]["invite_log_channel"]))
            if invite_log_ch:
                embed.add_field(name="Invite Log Channel", value=invite_log_ch.mention, inline=False)
            else:
                embed.add_field(name="Invite Log Channel", value="❌ Channel not found", inline=False)
        else:
            embed.add_field(name="Invite Log Channel", value="❌ Not configured", inline=False)
        
        if "welcome_channel" in channel_config[guild_id_str]:
            welcome_ch = bot.get_channel(int(channel_config[guild_id_str]["welcome_channel"]))
            if welcome_ch:
                embed.add_field(name="Welcome Channel", value=welcome_ch.mention, inline=False)
            else:
                embed.add_field(name="Welcome Channel", value="❌ Channel not found", inline=False)
        else:
            embed.add_field(name="Welcome Channel", value="❌ Not configured", inline=False)
    else:
        embed.description = "❌ No channels configured yet!\n\nUse `!setinvitelog #channel` to set invite log channel\nUse `!setwelcome #channel` to set welcome channel"
    
    await ctx.send(embed=embed)

@bot.command(name='setwelcomemessage')
@commands.has_permissions(administrator=True)
async def set_welcome_message(ctx, *, message: str):
    guild_id_str = str(ctx.guild.id)
    
    if guild_id_str not in channel_config:
        channel_config[guild_id_str] = {}
    
    channel_config[guild_id_str]["custom_welcome_message"] = message
    save_channel_config()
    
    embed = discord.Embed(
        title="✅ Custom Welcome Message Set",
        description="Your custom welcome message has been saved!",
        color=discord.Color.green()
    )
    embed.add_field(
        name="Message Preview",
        value=message,
        inline=False
    )
    embed.add_field(
        name="Available Placeholders",
        value=(
            "`{user}` - Mentions the new member\n"
            "`{server}` - Server name\n"
            "`{inviter}` - Mentions who invited them\n"
            "`{invite_count}` - Inviter's total invites"
        ),
        inline=False
    )
    await ctx.send(embed=embed)

@bot.command(name='resetwelcomemessage')
@commands.has_permissions(administrator=True)
async def reset_welcome_message(ctx):
    guild_id_str = str(ctx.guild.id)
    
    if guild_id_str in channel_config and "custom_welcome_message" in channel_config[guild_id_str]:
        del channel_config[guild_id_str]["custom_welcome_message"]
        save_channel_config()
        
        embed = discord.Embed(
            title="✅ Welcome Message Reset",
            description="Welcome message has been reset to default!",
            color=discord.Color.green()
        )
        await ctx.send(embed=embed)
    else:
        embed = discord.Embed(
            title="ℹ️ No Custom Message",
            description="No custom welcome message is set!",
            color=discord.Color.blue()
        )
        await ctx.send(embed=embed)

@bot.command(name='announce')
@commands.has_permissions(administrator=True)
async def announce(ctx, channel: discord.TextChannel, *, message: str):
    await channel.send(message)
    
    try:
        confirmation = discord.Embed(
            title="✅ Message Sent",
            description=f"Message sent to {channel.mention}",
            color=discord.Color.green()
        )
        await ctx.send(embed=confirmation, delete_after=5)
        await ctx.message.delete()
    except:
        pass

@bot.command(name='embedannounce')
@commands.has_permissions(administrator=True)
async def embed_announce(ctx, channel: discord.TextChannel, title: str = None, description: str = None, color: str = "blue", 
                         footer: str = None, image: str = None, thumbnail: str = None, timestamp: str = "yes"):
    
    color_map = {
        "red": discord.Color.red(),
        "blue": discord.Color.blue(),
        "green": discord.Color.green(),
        "gold": discord.Color.gold(),
        "orange": discord.Color.orange(),
        "purple": discord.Color.purple(),
        "dark_blue": discord.Color.dark_blue(),
        "dark_green": discord.Color.dark_green(),
        "dark_red": discord.Color.dark_red(),
        "teal": discord.Color.teal(),
    }
    
    embed_color = color_map.get(color.lower(), discord.Color.blue())
    
    embed = discord.Embed(color=embed_color)
    
    if title:
        embed.title = title
    
    if description:
        embed.description = description
    
    if footer:
        embed.set_footer(text=footer, icon_url=ctx.author.display_avatar.url)
    
    if image:
        embed.set_image(url=image)
    
    if thumbnail:
        embed.set_thumbnail(url=thumbnail)
    
    if timestamp.lower() in ["yes", "true", "1"]:
        embed.timestamp = datetime.now()
    
    try:
        await channel.send(embed=embed)
        
        confirmation = discord.Embed(
            title="✅ Embed Sent",
            description=f"Embed announcement sent to {channel.mention}",
            color=discord.Color.green()
        )
        await ctx.send(embed=confirmation, delete_after=5)
        try:
            await ctx.message.delete()
        except:
            pass
    except discord.Forbidden:
        error_embed = discord.Embed(
            title="❌ Error",
            description=f"I don't have permission to send messages in {channel.mention}",
            color=discord.Color.red()
        )
        await ctx.send(embed=error_embed)
    except Exception as e:
        error_embed = discord.Embed(
            title="❌ Error",
            description=f"Failed to send embed: {e}",
            color=discord.Color.red()
        )
        await ctx.send(embed=error_embed)

@bot.tree.command(name="ping", description="Check the bot's latency")
@app_commands.checks.has_permissions(administrator=True)
async def ping_slash(interaction: discord.Interaction):
    latency = round(bot.latency * 1000)
    embed = discord.Embed(
        title="🏓 Pong!",
        description=f"Bot latency: **{latency}ms**",
        color=discord.Color.green()
    )
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="help", description="Show all available commands")
@app_commands.checks.has_permissions(administrator=True)
async def help_slash(interaction: discord.Interaction):
    embed = discord.Embed(
        title="📚 Bot Commands",
        description="Here are all available commands:",
        color=discord.Color.blue()
    )
    
    embed.add_field(
        name="📊 Invite Tracking",
        value=(
            "`/invites [member]` - Check invite count\n"
            "`/leaderboard` - Top 10 inviters\n"
        ),
        inline=False
    )
    
    embed.add_field(
        name="🎖️ Role Management (Admin)",
        value=(
            "`/setroles` - Create default invite roles\n"
            "`/updateall` - Update all member roles\n"
            "`/addreward <invites> <role>` - Add custom reward\n"
            "`/removereward <role>` - Remove reward\n"
            "`/listrewards` - List all rewards\n"
            "`/clearrewards` - Reset to defaults\n"
        ),
        inline=False
    )
    
    embed.add_field(
        name="📢 Channel Config (Admin)",
        value=(
            "`/setinvitelog <channel>` - Set invite log channel\n"
            "`/setwelcome <channel>` - Set welcome channel\n"
            "`/channelconfig` - View channel settings\n"
        ),
        inline=False
    )
    
    embed.add_field(
        name="ℹ️ Bot Info",
        value=(
            "`/ping` - Check bot latency\n"
            "`/botinfo` - Bot information\n"
            "`/serverinfo` - Server information\n"
        ),
        inline=False
    )
    
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="botinfo", description="Display bot information")
@app_commands.checks.has_permissions(administrator=True)
async def botinfo_slash(interaction: discord.Interaction):
    embed = discord.Embed(
        title="🤖 Bot Information",
        color=discord.Color.purple()
    )
    
    embed.add_field(name="Bot Name", value=bot.user.name, inline=True)
    embed.add_field(name="Servers", value=str(len(bot.guilds)), inline=True)
    embed.add_field(name="Latency", value=f"{round(bot.latency * 1000)}ms", inline=True)
    embed.add_field(name="Version", value="discord.py " + discord.__version__, inline=True)
    
    embed.set_thumbnail(url=bot.user.display_avatar.url)
    embed.set_footer(text="Invite Tracker Bot")
    
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="serverinfo", description="Display server information")
@app_commands.checks.has_permissions(administrator=True)
async def serverinfo_slash(interaction: discord.Interaction):
    guild = interaction.guild
    
    embed = discord.Embed(
        title=f"📋 {guild.name}",
        color=discord.Color.blue()
    )
    
    embed.add_field(name="Owner", value=guild.owner.mention if guild.owner else "Unknown", inline=True)
    embed.add_field(name="Members", value=str(guild.member_count), inline=True)
    embed.add_field(name="Created", value=guild.created_at.strftime("%Y-%m-%d"), inline=True)
    embed.add_field(name="Roles", value=str(len(guild.roles)), inline=True)
    embed.add_field(name="Channels", value=str(len(guild.channels)), inline=True)
    embed.add_field(name="Boost Level", value=f"Level {guild.premium_tier}", inline=True)
    
    if guild.icon:
        embed.set_thumbnail(url=guild.icon.url)
    
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="invites", description="Check invite count for a member")
async def invites_slash(interaction: discord.Interaction, member: discord.Member = None):
    target_member = member if member is not None else interaction.user
    
    invite_count = get_user_invite_count(interaction.guild.id, target_member.id)
    
    embed = discord.Embed(
        title=f"Invite Stats for {target_member.display_name}",
        color=discord.Color.blue()
    )
    embed.add_field(name="Total Invites", value=str(invite_count), inline=False)
    
    guild_id_str = str(interaction.guild.id)
    member_id_str = str(target_member.id)
    
    if guild_id_str in user_invites and member_id_str in user_invites[guild_id_str]:
        invited_users = user_invites[guild_id_str][member_id_str]["invited_users"]
        if invited_users:
            users_list = "\n".join([f"• {u['username']}" for u in invited_users[:10]])
            if len(invited_users) > 10:
                users_list += f"\n...and {len(invited_users) - 10} more"
            embed.add_field(name="Invited Users", value=users_list, inline=False)
    
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="leaderboard", description="Show top 10 inviters")
async def leaderboard_slash(interaction: discord.Interaction):
    guild_id_str = str(interaction.guild.id)
    
    if guild_id_str not in user_invites or not user_invites[guild_id_str]:
        embed = discord.Embed(
            title="Leaderboard",
            description="No invite data available yet!",
            color=discord.Color.orange()
        )
        await interaction.response.send_message(embed=embed)
        return
    
    sorted_users = sorted(
        user_invites[guild_id_str].items(),
        key=lambda x: x[1]["count"],
        reverse=True
    )[:10]
    
    embed = discord.Embed(
        title="🏆 Top Inviters Leaderboard",
        color=discord.Color.gold()
    )
    
    leaderboard_text = ""
    medals = ["🥇", "🥈", "🥉"]
    for i, (user_id, data) in enumerate(sorted_users, 1):
        member = interaction.guild.get_member(int(user_id))
        name = member.display_name if member else f"User {user_id}"
        medal = medals[i-1] if i <= 3 else f"**{i}.**"
        leaderboard_text += f"{medal} {name} - **{data['count']}** invites\n"
    
    embed.description = leaderboard_text or "No data available"
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="setroles", description="Create default invite reward roles")
@app_commands.checks.has_permissions(administrator=True)
async def setroles_slash(interaction: discord.Interaction):
    guild = interaction.guild
    created_roles = []
    
    for threshold in DEFAULT_ROLE_THRESHOLDS:
        role = discord.utils.get(guild.roles, name=threshold["role_name"])
        if not role:
            role = await guild.create_role(name=threshold["role_name"], mentionable=True)
            created_roles.append(threshold["role_name"])
    
    embed = discord.Embed(
        title="Role Setup",
        color=discord.Color.blue()
    )
    
    if created_roles:
        embed.description = f"Created roles: {', '.join(created_roles)}"
    else:
        embed.description = "All default roles already exist!"
    
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="updateall", description="Update roles for all members based on invite counts")
@app_commands.checks.has_permissions(administrator=True)
async def updateall_slash(interaction: discord.Interaction):
    await interaction.response.defer()
    
    guild = interaction.guild
    guild_id_str = str(guild.id)
    
    if guild_id_str not in user_invites:
        embed = discord.Embed(
            title="Update Roles",
            description="No invite data available!",
            color=discord.Color.red()
        )
        await interaction.followup.send(embed=embed)
        return
    
    updated = 0
    for user_id, data in user_invites[guild_id_str].items():
        member = guild.get_member(int(user_id))
        if member:
            await assign_roles(member, data["count"])
            updated += 1
    
    embed = discord.Embed(
        title="Update Complete",
        description=f"Updated roles for {updated} members!",
        color=discord.Color.green()
    )
    await interaction.followup.send(embed=embed)

@bot.tree.command(name="addreward", description="Add a custom invite reward role")
@app_commands.checks.has_permissions(administrator=True)
async def addreward_slash(interaction: discord.Interaction, invites: int, role: discord.Role):
    guild_id_str = str(interaction.guild.id)
    role_id_str = str(role.id)
    
    if guild_id_str not in role_rewards:
        role_rewards[guild_id_str] = {}
    
    role_rewards[guild_id_str][role_id_str] = {
        "count": invites,
        "role_name": role.name
    }
    save_rewards()
    
    embed = discord.Embed(
        title="Reward Added",
        description=f"Successfully added reward!",
        color=discord.Color.green()
    )
    embed.add_field(name="Role", value=role.mention, inline=True)
    embed.add_field(name="Required Invites", value=str(invites), inline=True)
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="removereward", description="Remove a role from rewards")
@app_commands.checks.has_permissions(administrator=True)
async def removereward_slash(interaction: discord.Interaction, role: discord.Role):
    guild_id_str = str(interaction.guild.id)
    role_id_str = str(role.id)
    
    if guild_id_str in role_rewards and role_id_str in role_rewards[guild_id_str]:
        del role_rewards[guild_id_str][role_id_str]
        save_rewards()
        
        embed = discord.Embed(
            title="Reward Removed",
            description=f"Successfully removed {role.mention} from rewards!",
            color=discord.Color.green()
        )
        await interaction.response.send_message(embed=embed)
    else:
        embed = discord.Embed(
            title="Error",
            description=f"{role.mention} is not in the rewards list!",
            color=discord.Color.red()
        )
        await interaction.response.send_message(embed=embed)

@bot.tree.command(name="listrewards", description="List all current invite rewards")
@app_commands.checks.has_permissions(administrator=True)
async def listrewards_slash(interaction: discord.Interaction):
    guild_rewards = get_guild_rewards(interaction.guild.id)
    
    embed = discord.Embed(
        title="Invite Rewards",
        color=discord.Color.purple()
    )
    
    if not guild_rewards:
        embed.description = "No rewards configured!"
    else:
        rewards_text = ""
        for reward in guild_rewards:
            if "role_id" in reward:
                role = interaction.guild.get_role(int(reward["role_id"]))
                role_mention = role.mention if role else reward["role_name"]
            else:
                role_mention = reward["role_name"]
            rewards_text += f"**{reward['count']}** invites → {role_mention}\n"
        embed.description = rewards_text
    
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="clearrewards", description="Reset to default rewards")
@app_commands.checks.has_permissions(administrator=True)
async def clearrewards_slash(interaction: discord.Interaction):
    guild_id_str = str(interaction.guild.id)
    
    if guild_id_str in role_rewards:
        role_rewards[guild_id_str] = {}
        save_rewards()
        
        embed = discord.Embed(
            title="Rewards Cleared",
            description="All custom rewards have been removed! The bot will use default rewards.",
            color=discord.Color.orange()
        )
        await interaction.response.send_message(embed=embed)
    else:
        embed = discord.Embed(
            title="No Custom Rewards",
            description="No custom rewards to clear! The bot is using default rewards.",
            color=discord.Color.blue()
        )
        await interaction.response.send_message(embed=embed)

@bot.tree.command(name="setinvitelog", description="Set the channel for invite logs")
@app_commands.checks.has_permissions(administrator=True)
async def setinvitelog_slash(interaction: discord.Interaction, channel: discord.TextChannel):
    guild_id_str = str(interaction.guild.id)
    
    if guild_id_str not in channel_config:
        channel_config[guild_id_str] = {}
    
    channel_config[guild_id_str]["invite_log_channel"] = str(channel.id)
    save_channel_config()
    
    embed = discord.Embed(
        title="✅ Invite Log Channel Set",
        description=f"Invite logs will now be sent to {channel.mention}",
        color=discord.Color.green()
    )
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="setwelcome", description="Set the channel for welcome messages")
@app_commands.checks.has_permissions(administrator=True)
async def setwelcome_slash(interaction: discord.Interaction, channel: discord.TextChannel):
    guild_id_str = str(interaction.guild.id)
    
    if guild_id_str not in channel_config:
        channel_config[guild_id_str] = {}
    
    channel_config[guild_id_str]["welcome_channel"] = str(channel.id)
    save_channel_config()
    
    embed = discord.Embed(
        title="✅ Welcome Channel Set",
        description=f"Welcome messages will now be sent to {channel.mention}",
        color=discord.Color.green()
    )
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="channelconfig", description="View current channel configuration")
@app_commands.checks.has_permissions(administrator=True)
async def channelconfig_slash(interaction: discord.Interaction):
    guild_id_str = str(interaction.guild.id)
    
    embed = discord.Embed(
        title="📋 Channel Configuration",
        color=discord.Color.blue()
    )
    
    if guild_id_str in channel_config:
        if "invite_log_channel" in channel_config[guild_id_str]:
            invite_log_ch = bot.get_channel(int(channel_config[guild_id_str]["invite_log_channel"]))
            if invite_log_ch:
                embed.add_field(name="Invite Log Channel", value=invite_log_ch.mention, inline=False)
            else:
                embed.add_field(name="Invite Log Channel", value="❌ Channel not found", inline=False)
        else:
            embed.add_field(name="Invite Log Channel", value="❌ Not configured", inline=False)
        
        if "welcome_channel" in channel_config[guild_id_str]:
            welcome_ch = bot.get_channel(int(channel_config[guild_id_str]["welcome_channel"]))
            if welcome_ch:
                embed.add_field(name="Welcome Channel", value=welcome_ch.mention, inline=False)
            else:
                embed.add_field(name="Welcome Channel", value="❌ Channel not found", inline=False)
        else:
            embed.add_field(name="Welcome Channel", value="❌ Not configured", inline=False)
    else:
        embed.description = "❌ No channels configured yet!\n\nUse `/setinvitelog <channel>` to set invite log channel\nUse `/setwelcome <channel>` to set welcome channel"
    
    await interaction.response.send_message(embed=embed)

token = os.environ.get('DISCORD_BOT_TOKEN')

if not token:
    print("ERROR: DISCORD_BOT_TOKEN not found in environment variables!")
    print("Please set your Discord bot token in the Secrets.")
else:
    bot.run(token)
