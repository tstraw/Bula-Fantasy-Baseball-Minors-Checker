import json
import os
import sys
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import argparse

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from espn_api.baseball import League


# Google Sheets API scope
SCOPES = ['https://www.googleapis.com/auth/spreadsheets.readonly']


def load_config() -> dict:
    """Load configuration from config.json."""
    config_path = os.path.join(os.path.dirname(__file__), 'config.json')
    if not os.path.exists(config_path):
        print("Error: config.json not found. Please create it from config.example.json")
        sys.exit(1)

    with open(config_path, 'r') as f:
        return json.load(f)


def get_google_sheets_service():
    """Authenticate and return Google Sheets service."""
    creds = None
    token_path = 'token.json'
    creds_path = 'credentials.json'

    # Load existing credentials
    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)

    # If credentials are invalid or don't exist, authenticate
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(creds_path, SCOPES)
            creds = flow.run_local_server(port=0)

        # Save credentials for future runs
        with open(token_path, 'w') as token:
            token.write(creds.to_json())

    return build('sheets', 'v4', credentials=creds)


def parse_minor_league_rosters(sheet_data: List[List[str]]) -> Dict[str, List[str]]:
    """
    Parse the Google Sheet to extract minor league rosters for all teams.

    Returns a dict mapping team names to lists of minor league player names.
    """
    rosters = {}

    # The sheet has 2 rows of 6 team blocks each
    # Each block is approximately 52 rows tall and 4 columns wide
    # Based on the example: columns F-I (indices 5-8), rows 1-52 (indices 0-51)

    # Define the column positions for each of the 6 blocks in a row
    # Block 1: cols A-D (0-3), Block 2: cols F-I (5-8), Block 3: cols K-N (10-13)
    # Block 4: cols P-S (15-18), Block 5: cols U-X (20-23), Block 6: cols W-Z (22-25)
    # Actually, let me recalculate based on the example being F-I (5-8)

    # Each block is 4 columns wide, with a 1-column gap between blocks
    # Block positions (0-indexed column numbers):
    block_col_starts = [0, 5, 10, 15, 20, 25]  # A, F, K, P, U, Z
    block_row_start_1 = 0  # First row of blocks starts at row 0 (sheet row 1)
    block_row_start_2 = 54  # Second row of blocks starts at row 54 (sheet row 55)

    for row_of_blocks in [block_row_start_1, block_row_start_2]:
        for block_col in block_col_starts:
            try:
                # Extract team name from the first row, second column of the block
                team_row_idx = row_of_blocks
                team_col_idx = block_col + 1

                if team_row_idx >= len(sheet_data):
                    continue
                if team_col_idx >= len(sheet_data[team_row_idx]):
                    continue

                team_name = sheet_data[team_row_idx][team_col_idx]

                if not team_name or team_name.strip() == '':
                    continue

                # Find the "Minor League" section in this block
                minor_league_players = []
                found_minor_section = False
                skip_next_row = False  # Flag to skip the sub-header row

                # Search within the block (blocks can be up to 106 rows tall)
                for row_offset in range(1, 110):
                    row_idx = row_of_blocks + row_offset
                    if row_idx >= len(sheet_data):
                        break

                    row = sheet_data[row_idx]

                    # Check if this row contains "Minor League" header
                    # This row also has "Year" in the first column, so we detect it by "Minor League"
                    if block_col + 1 < len(row) and row[block_col + 1].strip() == "Minor League":
                        found_minor_section = True
                        skip_next_row = True  # Next row is sub-header, skip it
                        continue

                    # Skip the sub-header row (Player, Called Up?, Call Up Price)
                    if skip_next_row:
                        skip_next_row = False
                        continue

                    # If we're in the minor league section, extract player names
                    if found_minor_section:
                        # Player name is in the second column of the block
                        if block_col + 1 < len(row):
                            player_name = row[block_col + 1]

                            # Stop if we hit empty rows or end-of-section markers
                            if not player_name or player_name.strip() == '':
                                # Check if we hit the end by looking for "Minor Salary:" in adjacent column
                                continue

                            # Check for various end-of-section markers
                            player_clean = player_name.strip()
                            if any(marker in player_clean for marker in ['Salary:', 'Cap Penalties:', 'Cap Room:']):
                                break

                            # If we hit a row with "Year" in first column, we've reached the next block
                            if block_col < len(row) and row[block_col] == "Year":
                                break

                            minor_league_players.append(player_clean)

                            # Safety check: if we've collected more than 10 players, something is wrong
                            if len(minor_league_players) > 10:
                                break

                # Store roster even if empty (team has 0 minor league players)
                if team_name:
                    rosters[team_name] = minor_league_players

            except Exception as e:
                print(f"Warning: Error parsing block at row {row_of_blocks}, col {block_col}: {e}")
                continue

    return rosters


def get_minor_league_rosters(config: dict) -> Dict[str, List[str]]:
    """Fetch and parse minor league rosters from Google Sheets."""
    service = get_google_sheets_service()

    spreadsheet_id = config['google_sheets']['spreadsheet_id']
    worksheet_name = config['google_sheets']['worksheet_name']

    # Read the entire sheet
    # Extended to column AF to capture all team blocks (last block is Z-AC)
    result = service.spreadsheets().values().get(
        spreadsheetId=spreadsheet_id,
        range=f"{worksheet_name}!A1:AF200"  # Adjust range as needed
    ).execute()

    values = result.get('values', [])

    if not values:
        print("No data found in spreadsheet.")
        return {}

    return parse_minor_league_rosters(values)


def get_espn_league(config: dict) -> League:
    """Connect to ESPN fantasy league."""
    espn_config = config['espn']

    league = League(
        league_id=espn_config['league_id'],
        year=espn_config['year'],
        espn_s2=espn_config['espn_s2'],
        swid=espn_config['swid']
    )

    return league


def get_last_waiver_period_date() -> datetime:
    """
    Calculate the most recent waiver period end date.
    Waiver periods end on Sunday and Wednesday mornings.
    """
    today = datetime.now()

    # Get the day of week (0=Monday, 6=Sunday)
    weekday = today.weekday()

    # Days since last Sunday (6) or Wednesday (2)
    if weekday == 6:  # Today is Sunday
        # Check if it's morning (before noon) - if so, use last Wednesday
        if today.hour < 12:
            days_back = 4  # Go back to Wednesday
        else:
            days_back = 0  # Use today
    elif weekday < 2:  # Monday or Tuesday
        # Last waiver was Sunday
        days_back = weekday + 1
    elif weekday == 2:  # Today is Wednesday
        # Check if it's morning (before noon) - if so, use last Sunday
        if today.hour < 12:
            days_back = 3  # Go back to Sunday
        else:
            days_back = 0  # Use today
    elif weekday < 6:  # Thursday, Friday, Saturday
        # Last waiver was Wednesday
        days_back = weekday - 2
    else:  # Sunday
        days_back = 0

    last_waiver = today - timedelta(days=days_back)
    return last_waiver.replace(hour=0, minute=0, second=0, microsecond=0)


def get_waiver_adds(league: League, start_date: Optional[datetime] = None, debug: bool = False) -> List[Tuple[str, str]]:
    """
    Get all waiver wire additions since the specified date.

    Returns list of tuples: (team_name, player_name)
    """
    if start_date is None:
        start_date = get_last_waiver_period_date()

    waiver_adds = []

    # Get recent activity
    # Note: espn_api's activity might be limited, we'll get what we can
    try:
        activities = league.recent_activity(size=100)

        for activity in activities:
            # Debug: print activity structure
            if debug:
                print(f"\nDEBUG - Activity attributes: {dir(activity)}")
                print(f"DEBUG - Activity date: {activity.date}")
                if hasattr(activity, 'actions'):
                    print(f"DEBUG - Actions: {activity.actions}")

            # Filter for moves after start_date
            activity_date = datetime.fromtimestamp(activity.date / 1000)  # ESPN uses milliseconds

            if activity_date < start_date:
                continue

            # The espn_api Activity object structure doesn't have direct team info
            # We need to extract it from the actions themselves or match by other means
            # For now, we'll extract what we can from the actions
            if hasattr(activity, 'actions'):
                for action in activity.actions:
                    try:
                        # Actions are typically tuples like (action_type, player, ...)
                        # The structure can vary, so we'll handle it carefully
                        if len(action) < 2:
                            continue

                        action_type = str(action[0]).upper()

                        # Look for ADD actions
                        if 'ADD' in action_type:
                            # Try to extract player name
                            player = action[1]
                            player_name = player if isinstance(player, str) else getattr(player, 'name', str(player))

                            # Try to get team info - the action might have team in position 2 or later
                            team_name = "Unknown Team"
                            if len(action) > 2:
                                team_info = action[2]
                                if hasattr(team_info, 'team_name'):
                                    team_name = team_info.team_name
                                elif isinstance(team_info, str):
                                    team_name = team_info

                            waiver_adds.append((team_name, player_name))

                            if debug:
                                print(f"DEBUG - Found waiver add: {team_name} adding {player_name}")
                    except Exception as action_error:
                        if debug:
                            print(f"DEBUG - Error processing action: {action_error}")
                        continue
    except Exception as e:
        print(f"Warning: Error fetching ESPN activities: {e}")
        print("This might happen if the ESPN API structure has changed or activity data is unavailable.")
        print("\nTIP: Run with --debug flag to see activity structure and help troubleshoot.")

    return waiver_adds


def check_conflicts(waiver_adds: List[Tuple[str, str]],
                   minor_rosters: Dict[str, List[str]]) -> List[Dict[str, str]]:
    """
    Check for conflicts between waiver adds and minor league rosters.

    Returns list of conflicts with details.
    """
    conflicts = []

    for adding_team, player_name in waiver_adds:
        # Check if this player is on any team's minor league roster
        for roster_team, minor_players in minor_rosters.items():
            # Case-insensitive comparison, strip whitespace
            player_clean = player_name.strip().lower()

            for minor_player in minor_players:
                minor_player_clean = minor_player.strip().lower()

                if player_clean == minor_player_clean:
                    conflicts.append({
                        'adding_team': adding_team,
                        'player': player_name,
                        'minor_league_team': roster_team
                    })
                    break

    return conflicts


def print_report(conflicts: List[Dict[str, str]], start_date: datetime):
    """Print a detailed report of conflicts."""
    print("\n" + "="*80)
    print(f"FANTASY BASEBALL MINOR LEAGUE CONFLICT REPORT")
    print(f"Checking waivers since: {start_date.strftime('%Y-%m-%d')}")
    print("="*80 + "\n")

    if not conflicts:
        print("✓ No conflicts found! All waiver adds are valid.")
    else:
        print(f"⚠ Found {len(conflicts)} conflict(s):\n")

        for i, conflict in enumerate(conflicts, 1):
            print(f"{i}. CONFLICT DETECTED")
            print(f"   Team attempting add: {conflict['adding_team']}")
            print(f"   Player: {conflict['player']}")
            print(f"   Already on minor league roster of: {conflict['minor_league_team']}")
            print()

    print("="*80 + "\n")


def main():
    parser = argparse.ArgumentParser(
        description='Check ESPN fantasy baseball waiver adds against minor league rosters'
    )
    parser.add_argument(
        '--since',
        type=str,
        help='Check waivers since this date (YYYY-MM-DD). Default: last waiver period (Sun/Wed)'
    )
    parser.add_argument(
        '--debug',
        action='store_true',
        help='Enable debug output to troubleshoot ESPN API activity parsing'
    )
    parser.add_argument(
        '--test',
        action='store_true',
        help='Test mode: validate setup and show parsed data without checking waivers'
    )

    args = parser.parse_args()

    # Parse start date if provided
    start_date = None
    if args.since:
        try:
            start_date = datetime.strptime(args.since, '%Y-%m-%d')
        except ValueError:
            print(f"Error: Invalid date format '{args.since}'. Use YYYY-MM-DD")
            sys.exit(1)

    print("Loading configuration...")
    config = load_config()
    print("✓ Configuration loaded successfully\n")

    print("Fetching minor league rosters from Google Sheets...")
    minor_rosters = get_minor_league_rosters(config)
    print(f"✓ Found {len(minor_rosters)} teams with minor league rosters\n")

    # In test mode, show all the parsed rosters
    if args.test:
        print("="*80)
        print("MINOR LEAGUE ROSTERS")
        print("="*80 + "\n")
        for team, players in sorted(minor_rosters.items()):
            print(f"\n{team} ({len(players)} players):")
            for i, player in enumerate(players, 1):
                print(f"  {i}. {player}")
        print("\n" + "="*80 + "\n")

    print("Connecting to ESPN league...")
    league = get_espn_league(config)
    print(f"✓ Connected to ESPN league: {league.settings.name}")
    print(f"  Season: {league.year}")
    print(f"  Teams: {len(league.teams)}")

    if args.test:
        print("\n" + "="*80)
        print("ESPN LEAGUE TEAMS")
        print("="*80 + "\n")
        for team in league.teams:
            # team.owners is a list of dicts or strings, extract owner names
            if hasattr(team, 'owners') and team.owners:
                owner_names = []
                for owner in team.owners:
                    if isinstance(owner, dict):
                        # Extract name from dict (could be 'firstName', 'lastName', or 'displayName')
                        name = owner.get('displayName') or owner.get('firstName', '') + ' ' + owner.get('lastName', '')
                        owner_names.append(name.strip())
                    else:
                        owner_names.append(str(owner))
                owners = ', '.join(owner_names) if owner_names else 'Unknown'
            else:
                owners = 'Unknown'
            print(f"  • {team.team_name} (Owner: {owners})")
        print("\n" + "="*80)
        print("\n✓ Setup validation complete!")
        print("Your Google Sheets and ESPN connections are working correctly.")
        print("\nRun without --test flag to check for waiver conflicts.")
        return

    if start_date is None:
        start_date = get_last_waiver_period_date()

    print(f"\nFetching waiver adds since {start_date.strftime('%Y-%m-%d')}...")
    waiver_adds = get_waiver_adds(league, start_date, debug=args.debug)
    print(f"Found {len(waiver_adds)} waiver addition(s)")

    if args.debug:
        print("\n=== Minor League Rosters (Debug) ===")
        for team, players in minor_rosters.items():
            print(f"{team}: {', '.join(players[:3])}{'...' if len(players) > 3 else ''}")

    print("\nChecking for conflicts...")
    conflicts = check_conflicts(waiver_adds, minor_rosters)

    print_report(conflicts, start_date)


if __name__ == "__main__":
    main()
