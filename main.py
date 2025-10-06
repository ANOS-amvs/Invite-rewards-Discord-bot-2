import discord
from discord.ext import commands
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

INVITE_DATA_FILE = 'invite_data.json'
REWARDS_DATA_FILE = 'rewards_data.json'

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
    
    for guild in bot.guilds:
        await update_invites(guild)
    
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
                    
                    channel = discord.utils.get(guild.text_channels, name='general') or guild.system_channel
                    if channel:
                        embed = discord.Embed(
                            title="Welcome!",
                            description=f"{member.mention} just joined the server!",
                            color=discord.Color.green()
                        )
                        embed.add_field(name="Invited by", value=inviter.mention, inline=True)
                        embed.add_field(name="Total Invites", value=str(invite_count), inline=True)
                        embed.set_thumbnail(url=member.display_avatar.url)
                        await channel.send(embed=embed)
                    
                    break
    
    await update_invites(guild)

@bot.event
async def on_member_remove(member):
    guild = member.guild
    guild_id_str = str(guild.id)
    
    if guild_id_str in user_invites:
        for inviter_id, data in user_invites[guild_id_str].items():
            for invited_user in data["invited_users"]:
                if invited_user["user_id"] == str(member.id):
                    data["count"] -= 1
                    data["invited_users"].remove(invited_user)
                    save_invite_data()
                    
                    inviter_member = guild.get_member(int(inviter_id))
                    if inviter_member:
                        await assign_roles(inviter_member, data["count"])
                    
                    channel = discord.utils.get(guild.text_channels, name='general') or guild.system_channel
                    if channel:
                        embed = discord.Embed(
                            title="Member Left",
                            description=f"{member} left the server",
                            color=discord.Color.red()
                        )
                        embed.add_field(name="Inviter", value=f"<@{inviter_id}>", inline=True)
                        embed.add_field(name="Updated Invites", value=str(data["count"]), inline=True)
                        await channel.send(embed=embed)
                    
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

token = os.environ.get('DISCORD_BOT_TOKEN')

if not token:
    print("ERROR: DISCORD_BOT_TOKEN not found in environment variables!")
    print("Please set your Discord bot token in the Secrets.")
else:
    bot.run(token)
