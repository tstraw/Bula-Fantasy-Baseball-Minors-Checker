# Fantasy Baseball Minors Checker

A command-line tool to check ESPN fantasy baseball waiver wire additions against minor league rosters tracked in Google Sheets.

## Purpose

This tool helps league managers validate waiver wire transactions by checking if players being added are already rostered on another team's minor league roster. This prevents conflicts and ensures fair play in leagues that maintain separate minor league rosters.

## Features

- Fetches recent waiver wire additions from ESPN fantasy baseball
- Reads minor league rosters from a Google Sheet
- Cross-references additions against all minor league rosters
- Generates detailed conflict reports
- Automatically checks the most recent waiver period (Sundays and Wednesdays)
- Optional date range specification for custom periods

## Prerequisites

### Python Environment

This tool uses **uv**, a fast Python package manager. If you don't have it installed:

**On Windows (PowerShell):**
```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

**On Linux/WSL/macOS:**
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

After installation, restart your terminal for the changes to take effect.

### Windows Users: WSL Setup (Recommended)

If you're on Windows, we recommend using **Windows Subsystem for Linux (WSL)** for the best experience:

1. **Install WSL** (Windows 10/11):
   - Open PowerShell as Administrator
   - Run: `wsl --install`
   - Restart your computer when prompted

2. **Set up Ubuntu** (default Linux distribution):
   - After restart, WSL will automatically open and ask you to create a username and password
   - Remember these credentials - you'll need them for sudo commands

3. **Install uv in WSL**:
   - Open your WSL terminal (search "Ubuntu" in Start menu)
   - Run: `curl -LsSf https://astral.sh/uv/install.sh | sh`
   - Restart your terminal

**Note:** You can also run this tool directly on Windows (without WSL), but WSL provides better compatibility with Python development tools.

## Setup

**Quick Checklist:**
- [ ] Install dependencies with `uv sync`
- [ ] Create `credentials.json` from Google Cloud Console (see instructions below)
- [ ] Create `config.json` from `config.example.json` with your ESPN credentials
- [ ] Run the tool - you'll authorize Google Sheets access on first run

### 1. Install Dependencies

```bash
uv sync
```

### 2. Configure ESPN Credentials

Copy the example config and add your ESPN credentials:

```bash
cp config.example.json config.json
```

Edit `config.json` and fill in your ESPN details:
- `league_id`: Your ESPN league ID (from the URL)
- `year`: Current season year
- `swid`: Your SWID cookie (from browser dev tools when logged into ESPN)
- `espn_s2`: Your espn_s2 cookie (from browser dev tools)

### 3. Set Up Google Sheets Access

#### Generate OAuth Credentials

You need to create OAuth 2.0 credentials via Google Cloud Console:

1. **Enable the Google Sheets API**
   - Go to the [Google Cloud Console](https://console.cloud.google.com/)
   - Create a new project or select an existing one
   - Navigate to **APIs & Services > Library**
   - Search for "Google Sheets API" and click **Enable**

2. **Configure the OAuth Consent Screen**
   - Go to **Menu > Google Auth platform > Branding** (or **APIs & Services > OAuth consent screen**)
   - If setting up Google Auth platform for the first time, click **Get Started**
   - Under **App Information**:
     - Enter an **App name** (e.g., "Fantasy Baseball Minors Checker")
     - Select your email for **User support email**
     - Click **Next**
   - Under **Audience**: Select **Internal**
   - Click **Next**
   - Under **Contact Information**: Enter your email address
   - Click **Next**
   - Under **Finish**: Review and accept the Google API Services User Data Policy
   - Click **Continue** then **Create**

3. **Create OAuth 2.0 Client ID**
   - Go to **Menu > Google Auth platform > Clients** (or **APIs & Services > Credentials**)
   - Click **Create Client** (or **Create Credentials > OAuth client ID**)
   - Select **Application type > Desktop app**
   - Enter a **Name** (e.g., "Fantasy Baseball Desktop Client")
   - Click **Create**

4. **Download Credentials**
   - Find your newly created OAuth 2.0 Client ID
   - Click the download button (⬇️) to download the JSON file
   - Save it as `credentials.json` in the project root directory

   Alternatively, copy `credentials.example.json` to `credentials.json` and fill in your values from the Google Cloud Console.

#### First Run Authorization

1. On first run, you'll be prompted to authorize access to your Google account in a browser window
2. Sign in with the Google account that has access to your league spreadsheet
3. Grant the requested permissions
4. The tool will save authorization tokens in `token.json` for future use (no need to re-authorize)

## Usage

### Test Your Setup

Before the season starts, validate that everything is working:

```bash
uv run python main.py --test
```

This will:
- ✓ Connect to Google Sheets and parse all minor league rosters
- ✓ Connect to ESPN and show league information
- ✓ Display all parsed teams and players for verification

**Run this first** to make sure your credentials and sheet parsing are working correctly!

### Check Most Recent Waiver Period

By default, the tool checks waivers since the last waiver period (Sunday or Wednesday):

```bash
uv run python main.py
```

### Check Custom Date Range

Specify a start date to check waivers since that date:

```bash
uv run python main.py --since 2026-02-01
```

### Debug Mode

If you're having issues with ESPN activity parsing, enable debug mode to see the raw activity structure:

```bash
uv run python main.py --debug
```

This will show you what attributes are available on the ESPN Activity objects, which can help troubleshoot any API changes.

## How It Works

1. **Fetches Minor League Rosters**: Reads your Google Sheet to extract all teams' minor league rosters
2. **Gets Waiver Additions**: Connects to ESPN to fetch recent waiver wire additions
3. **Cross-References**: Compares each waiver add against all minor league rosters
4. **Reports Conflicts**: Displays any conflicts with details:
   - Which team attempted the add
   - Player name
   - Which team has that player on their minor league roster

## Example Output

```
================================================================================
FANTASY BASEBALL MINOR LEAGUE CONFLICT REPORT
Checking waivers since: 2026-02-09
================================================================================

⚠ Found 2 conflict(s):

1. CONFLICT DETECTED
   Team attempting add: Team Smith
   Player: Dylan Crews
   Already on minor league roster of: Project Donkey

2. CONFLICT DETECTED
   Team attempting add: Team Jones
   Player: Coby Mayo
   Already on minor league roster of: Project Donkey

================================================================================
```

## Google Sheet Structure

The tool expects a Google Sheet with the following structure:
- Multiple team "blocks" arranged in a 2x6 grid (12 teams total)
- Each block contains a major league roster section and a minor league section
- Minor league section is marked with "Minor League" header
- Player names are extracted from the first column of the minor league section

## Troubleshooting

### "config.json not found"
Make sure you've created `config.json` from the example template.

### "No data found in spreadsheet"
Verify your Google Sheet ID and worksheet name in `config.json`.

### ESPN authentication issues
Your SWID and espn_s2 cookies may have expired. Get fresh ones from your browser:
1. Log into ESPN
2. Open browser developer tools (F12)
3. Go to Application/Storage > Cookies
4. Find `SWID` and `espn_s2` values
5. Update `config.json`

### Google Sheets authentication
On first run, you'll need to authorize the app in your browser. The authorization is saved for future runs.

## Security Note

Keep these files private - they contain sensitive credentials:
- `credentials.json` - OAuth client secrets from Google Cloud Console
- `config.json` - ESPN authentication cookies and configuration
- `token.json` - Auto-generated Google OAuth tokens

These files are already in `.gitignore` to prevent accidental commits. Safe template versions are provided:
- `credentials.example.json` - Template for OAuth credentials
- `config.example.json` - Template for ESPN configuration
