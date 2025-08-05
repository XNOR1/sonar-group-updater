import requests
import paramiko
import re
import json
import time
import os
import logging
from datetime import datetime
from logging.handlers import TimedRotatingFileHandler

# -----------------------
# Logging Configuration
# -----------------------

# Create logs directory if it doesn't exist
if not os.path.exists('logs'):
    os.makedirs('logs')

# Configure logging with time-based rotation
log_path = "/app/logs/group_assignment.log" if os.path.exists("/app/logs") else "logs/group_assignment.log"

logger = logging.getLogger("group_assigner")
logger.setLevel(logging.INFO)

# Console handler (prints logs to terminal)
console_handler = logging.StreamHandler()
console_handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))

# Rotating file handler (logs rotate every midnight and keep last 7 days)
file_handler = TimedRotatingFileHandler(log_path, when="midnight", interval=1, backupCount=7, utc=True)
file_handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))

# Add handlers to logger
logger.addHandler(console_handler)
logger.addHandler(file_handler)

# -----------------------
# Configuration
# -----------------------

# Sonar API configuration
SONAR_URL = os.environ.get('SONAR_URL', 'https://marshallfibernet.sonar.software/api/graphql')
SONAR_TOKEN = os.environ.get('SONAR_TOKEN',
                             'Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJSUzI1NiJ9.eyJhdWQiOiIxIiwianRpIjoiZDMwODU1MDE2MzgyMGYxMDNkMzNlOTdiYzJlMzAxMzc1NjA2NjcwNjAxODFjMmYxZGUxNGQ2NGQ1YzY4YTVhY2Y4ODhlMWY3MDlmY2I5MzkiLCJpYXQiOjE3MTE2NTg1MDMuNzM4NiwibmJmIjoxNzExNjU4NTAzLjczODYsImV4cCI6MjE0NTkxNjgwMC4wODI2LCJzdWIiOiIzIiwic2NvcGVzIjpbXX0.CoDQ9jTctvn3GN_UVnK4N4-FxrACMvAeshxaKO1pyCH715FW2Bb6I_ooK1rSoBExw7B8tHvuz-jC6X4jBCa9qkk_BaEn8ICf9vYcDD-tsASBfvlRcrfpmgw3Ag6wNzMp69mOHWWhkrw81mVuqbRpi-xuxlJcquOrLoXeo9pz7rt86wqD8JNJaQCF0PcOhDjydumC-mPsRFDn9kniniZAjgCI2POpYNU0sWjehzs03XhAfHJuTRsFN-KewVbuNNaQwjBN-paz4unnmGiHmNDBaSwUgl_xk03qn8QUAkj6yY2xiefPj5p2O1iccKe7iNp95tyGcw1zJKbI9kvWyDSPZXmqdi-SI3fTct8YonDokOsDiexS_bNusHcU9O0baiMQE16HdTPmir5P8KfIk8FczpQKga_jPBetibmF3kNa5WuCzuPBc0Rm8dclYpsOnQ8XwdH6WF3olBYX97QLYZfgriZWNBiLyjefU2O_Xk1tci2o1H7cLl0-KGCzH1ttk0fKbYskY8hWIIGqRDSI5HqpB4ocjFS2lOeRk17r-uHNALahno_aRliE3ey8VNWI9NEpAhHMrYMC8uTUxVTbLeBtGikhx3MyUaWoTZCHVenS5MfQ6LtgBiw0SXffUrIAZbZLXHr7HNwAVr9Yi33HwC9gLb5hILMUYC1gwksrWlCEgXI')
HEADERS = {
    'Content-Type': 'application/json',
    'Authorization': SONAR_TOKEN
}

# MikroTik SSH configuration
MIKROTIK_HOST = os.environ.get('MIKROTIK_HOST', '172.28.0.250')
MIKROTIK_PORT = int(os.environ.get('MIKROTIK_PORT', '22'))
MIKROTIK_USERNAME = os.environ.get('MIKROTIK_USERNAME', 'admin')
MIKROTIK_PASSWORD = os.environ.get('MIKROTIK_PASSWORD', 'Blam317OnTheR@1n')

# Script execution configuration
RUN_ONCE = os.environ.get("RUN_ONCE", "False").lower() == "true"
CHECK_INTERVAL_SECONDS = int(os.environ.get("CHECK_INTERVAL_SECONDS", "86400"))  # Default to 24 hours

# Mapping of nodes to account group IDs (adjust as needed)
node_to_group = {
    "Node_1": 2,
    "Node_2": 3,
    "Node_3": 4,
    "Node_4": 5,
    "Node_5": 6,
    "Node_6": 7,
    "Node_7": 8,
    "Node_8": 9,
    "Node_9": 10,
    "Node_10": 11,
    "Node_11": 12,
    "Node_12": 13,
    "Node_13": 14,
    "Node_14": 15,
    "Node_15": 16,
    "Node_16": 17,
    "Node_17": 18,
    "Node_18": 19,
    "Node_19": 20,
    "Node_20": 21,
    "Node_21": 27,
    "Node_22": 22,
    "Node_23": 23,
    "Node_24": 24,
    "Node_F": 25,
    "PSB": 62,
    "200k": 61,
    "Crary_St_Apartments": 26
}

# -----------------------
# GraphQL Queries/Mutations with Pagination
# -----------------------

# Paginated query to get accounts with their MAC addresses from Sonar
query_accounts_mac_paginated = """
query($paginator: Paginator) {
  accounts(paginator: $paginator) {
    entities {
      id
      radius_accounts {
        entities {
          username
        }
      }
    }
    page_info {
      page
      total_pages
      total_count
      records_per_page
    }
  }
}
"""

# Paginated query to fetch all accounts and their group assignments
query_all_accounts_paginated = """
query($paginator: Paginator) {
  accounts(paginator: $paginator) {
    entities {
      id
      account_groups {
        entities {
          id
        }
      }
    }
    page_info {
      page
      total_pages
      total_count
      records_per_page
    }
  }
}
"""

# Mutation to update account groups
mutation_update = """
mutation UpdateAccountGroups($id: Int64Bit!, $input: UpdateAccountMutationInput!) {
  updateAccount(id: $id, input: $input) {
    id
    account_groups {
      entities {
        id
        name
      }
    }
  }
}
"""


# -----------------------
# Functions for Sonar API
# -----------------------

def normalize_mac(mac):
    """Normalize MAC addresses to uppercase with colons."""
    return mac.upper().replace('-', ':').strip()


def fetch_sonar_accounts():
    """Fetch all accounts with MAC addresses from Sonar using pagination."""
    all_entities = []
    page = 1
    records_per_page = 10000
    while True:
        variables = {"paginator": {"page": page, "records_per_page": records_per_page}}
        response = requests.post(SONAR_URL, headers=HEADERS,
                                 json={'query': query_accounts_mac_paginated, 'variables': variables})
        if response.status_code != 200:
            logger.error(f"HTTP Error fetching Sonar accounts: {response.status_code}")
            return None
        data = response.json()
        if 'errors' in data:
            logger.error(f"GraphQL Error: {data['errors']}")
            return None
        accounts_data = data["data"]["accounts"]
        entities = accounts_data["entities"]
        all_entities.extend(entities)
        page_info = accounts_data["page_info"]
        logger.info(f"Fetched page {page} of {page_info['total_pages']} (records: {len(entities)})")
        if page >= page_info["total_pages"]:
            break
        page += 1
    # Return data in the same structure as expected by build_account_mac_map
    return {"data": {"accounts": {"entities": all_entities}}}


def build_account_mac_map(data):
    """Build a mapping of normalized MAC address to account ID from Sonar data."""
    mac_to_account = {}
    try:
        accounts = data["data"]["accounts"]["entities"]
        for account in accounts:
            account_id = account["id"]
            radius_accounts = account.get("radius_accounts", {}).get("entities", [])
            if radius_accounts:
                mac = normalize_mac(radius_accounts[0].get("username", ""))
                if mac:
                    mac_to_account[mac] = account_id
    except Exception as e:
        logger.error(f"Error building account MAC map: {e}")
    return mac_to_account


def fetch_current_account_groups():
    """Fetch all accounts and their group assignments from Sonar using pagination."""
    all_entities = []
    page = 1
    records_per_page = 10000
    while True:
        variables = {"paginator": {"page": page, "records_per_page": records_per_page}}
        response = requests.post(SONAR_URL, headers=HEADERS,
                                 json={'query': query_all_accounts_paginated, 'variables': variables})
        if response.status_code != 200:
            logger.error(f"HTTP Error fetching account groups: {response.status_code}")
            return None
        data = response.json()
        if 'errors' in data:
            logger.error(f"GraphQL Error: {data['errors']}")
            return None
        accounts_data = data["data"]["accounts"]
        entities = accounts_data["entities"]
        all_entities.extend(entities)
        page_info = accounts_data["page_info"]
        logger.info(f"Fetched groups page {page} of {page_info['total_pages']} (records: {len(entities)})")
        if page >= page_info["total_pages"]:
            break
        page += 1
    return {"data": {"accounts": {"entities": all_entities}}}


def build_account_group_map(data):
    """Build a mapping of account ID to list of group IDs."""
    account_groups_map = {}
    try:
        accounts = data["data"]["accounts"]["entities"]
        for account in accounts:
            acc_id = account["id"]
            groups = account.get("account_groups", {}).get("entities", [])
            group_ids = [int(group["id"]) for group in groups if "id" in group]
            account_groups_map[acc_id] = group_ids
    except Exception as e:
        logger.error(f"Error building account groups map: {e}")
    return account_groups_map


def update_account_group(account_id, account_group_id):
    """Update an account's group assignment via Sonar API."""
    variables = {
        "id": account_id,
        "input": {
            "account_group_ids": [account_group_id]
        }
    }
    try:
        response = requests.post(SONAR_URL, headers=HEADERS, json={'query': mutation_update, 'variables': variables})
        if response.status_code == 200:
            response_json = response.json()
            # Debug: print full response for inspection
            logger.info(f"Response for account {account_id} update: {json.dumps(response_json, indent=2)}")
            if 'errors' in response_json:
                logger.error(f"GraphQL Error for account {account_id}: {response_json['errors']}")
            else:
                logger.info(f"Successfully updated account {account_id} to group {account_group_id}")
        else:
            logger.error(f"HTTP Error {response.status_code} for account {account_id}: {response.text}")
    except requests.exceptions.RequestException as e:
        logger.error(f"Request error while updating account {account_id}: {e}")


# -----------------------
# Functions for MikroTik DHCP Data via SSH
# -----------------------

def fetch_mikrotik_dhcp_leases():
    """Connect via SSH to the MikroTik router and fetch DHCP lease information."""
    leases_output = ""
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(MIKROTIK_HOST, port=MIKROTIK_PORT, username=MIKROTIK_USERNAME, password=MIKROTIK_PASSWORD,
                    look_for_keys=False)
        command = "ip dhcp-server lease print proplist=mac-address,agent-circuit-id"
        stdin, stdout, stderr = ssh.exec_command(command)
        leases_output = stdout.read().decode('utf-8')
        ssh.close()
    except Exception as e:
        logger.error(f"SSH error fetching DHCP leases: {e}")
    return leases_output


def parse_dhcp_leases(output):
    """
    Parse the MikroTik DHCP lease output and return a mapping of normalized MAC address to node.
    Example line:
      0 R 78:9A:18:4A:A0:BD Node_12-Switch_3-Port_12
    We extract the MAC address and, from the agent-circuit-id, take the portion before the first '-' as the node.
    """
    mac_to_node = {}
    lines = output.splitlines()
    for line in lines:
        # Skip header lines or empty lines
        if not line.strip() or line.startswith("Flags:") or line.startswith("#"):
            continue
        parts = line.split()
        # Expect at least 4 parts: index, flags, MAC, agent-circuit-id
        if len(parts) >= 4:
            mac = normalize_mac(parts[2])
            agent_circuit = parts[3]
            # Extract the node from agent-circuit-id (portion before the first hyphen)
            node = agent_circuit.split('-')[0].strip()
            mac_to_node[mac] = node
    return mac_to_node


# -----------------------
# Main Process
# -----------------------

def process_group_assignments():
    """Main function to process group assignments."""
    logger.info("Starting group assignment process")

    # Step 1: Fetch Sonar accounts with MAC addresses (all pages)
    sonar_data = fetch_sonar_accounts()
    if sonar_data is None:
        logger.error("Failed to fetch Sonar accounts.")
        return
    mac_to_account = build_account_mac_map(sonar_data)
    logger.info(f"Fetched {len(mac_to_account)} accounts from Sonar.")

    # Step 2: Fetch current account groups from Sonar (all pages)
    groups_data = fetch_current_account_groups()
    if groups_data is None:
        logger.error("Failed to fetch current account groups.")
        return
    account_groups_map = build_account_group_map(groups_data)

    # Step 3: Fetch DHCP lease data from the MikroTik router via SSH
    dhcp_output = fetch_mikrotik_dhcp_leases()
    if not dhcp_output:
        logger.error("Failed to fetch DHCP lease data.")
        return
    mac_to_node = parse_dhcp_leases(dhcp_output)
    logger.info(f"Fetched {len(mac_to_node)} DHCP leases.")

    # Step 4: Map Sonar accounts to nodes using MAC addresses
    account_node_mapping = {}
    for mac, account_id in mac_to_account.items():
        if mac in mac_to_node:
            account_node_mapping[account_id] = mac_to_node[mac]
    logger.info(f"Mapping found for {len(account_node_mapping)} accounts based on MAC addresses.")

    # Step 5: For each mapped account, check current groups and update if necessary
    updates_made = 0
    skipped = 0
    errors = 0

    for account_id, node in account_node_mapping.items():
        # Skip update if account is already in Crary St Apartments (group id 26)
        current_groups = account_groups_map.get(account_id, [])
        if 26 in current_groups:
            logger.info(f"Skipping account {account_id} (already in Crary St Apartments).")
            skipped += 1
            continue

        # Check if node has a valid mapping to a group ID
        if node in node_to_group:
            group_id = node_to_group[node]
            update_account_group(account_id, group_id)
            updates_made += 1
        else:
            logger.warning(f"No valid group mapping for account {account_id} with node {node}.")
            errors += 1

    logger.info(f"Group assignment process completed. Updates: {updates_made}, Skipped: {skipped}, Errors: {errors}")
    return updates_made + skipped + errors


# -----------------------
# Main Function
# -----------------------

def main():
    """Main function to run the group assignment process periodically."""
    logger.info("Starting automated group assignment service")
    logger.info(f"Connected to Sonar API endpoint: {SONAR_URL}")
    logger.info(f"Connected to MikroTik router: {MIKROTIK_HOST}")

    if RUN_ONCE:
        logger.info("Running in one-time mode")
        process_group_assignments()
        logger.info("Finished one-time execution")
        return

    while True:
        try:
            # Log with timestamp when we start
            current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            logger.info(f"Starting scheduled group assignment cycle at {current_time}")

            # Run the process
            process_group_assignments()

            # Log the next scheduled run
            next_run = datetime.fromtimestamp(time.time() + CHECK_INTERVAL_SECONDS)
            logger.info(f"Group assignment completed. Next run scheduled for {next_run.strftime('%Y-%m-%d %H:%M:%S')}")

            # Sleep until next run
            logger.info(f"Sleeping for {CHECK_INTERVAL_SECONDS} seconds ({CHECK_INTERVAL_SECONDS / 3600:.1f} hours)")
            time.sleep(CHECK_INTERVAL_SECONDS)
        except Exception as e:
            logger.error(f"Error in main loop: {e}")
            # Sleep for a shorter time if there was an error
            logger.info("Sleeping for 10 minutes before retry")
            time.sleep(600)  # 10 minutes


if __name__ == "__main__":
    main()





























# import requests
# import paramiko
# import re
# import json
#
# #-----------------------
# # Configuration
# #-----------------------
#
# # Sonar API configuration
# SONAR_URL = 'https://marshallfibernet.sonar.software/api/graphql'
# SONAR_TOKEN = 'Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJSUzI1NiJ9.eyJhdWQiOiIxIiwianRpIjoiZDMwODU1MDE2MzgyMGYxMDNkMzNlOTdiYzJlMzAxMzc1NjA2NjcwNjAxODFjMmYxZGUxNGQ2NGQ1YzY4YTVhY2Y4ODhlMWY3MDlmY2I5MzkiLCJpYXQiOjE3MTE2NTg1MDMuNzM4NiwibmJmIjoxNzExNjU4NTAzLjczODYsImV4cCI6MjE0NTkxNjgwMC4wODI2LCJzdWIiOiIzIiwic2NvcGVzIjpbXX0.CoDQ9jTctvn3GN_UVnK4N4-FxrACMvAeshxaKO1pyCH715FW2Bb6I_ooK1rSoBExw7B8tHvuz-jC6X4jBCa9qkk_BaEn8ICf9vYcDD-tsASBfvlRcrfpmgw3Ag6wNzMp69mOHWWhkrw81mVuqbRpi-xuxlJcquOrLoXeo9pz7rt86wqD8JNJaQCF0PcOhDjydumC-mPsRFDn9kniniZAjgCI2POpYNU0sWjehzs03XhAfHJuTRsFN-KewVbuNNaQwjBN-paz4unnmGiHmNDBaSwUgl_xk03qn8QUAkj6yY2xiefPj5p2O1iccKe7iNp95tyGcw1zJKbI9kvWyDSPZXmqdi-SI3fTct8YonDokOsDiexS_bNusHcU9O0baiMQE16HdTPmir5P8KfIk8FczpQKga_jPBetibmF3kNa5WuCzuPBc0Rm8dclYpsOnQ8XwdH6WF3olBYX97QLYZfgriZWNBiLyjefU2O_Xk1tci2o1H7cLl0-KGCzH1ttk0fKbYskY8hWIIGqRDSI5HqpB4ocjFS2lOeRk17r-uHNALahno_aRliE3ey8VNWI9NEpAhHMrYMC8uTUxVTbLeBtGikhx3MyUaWoTZCHVenS5MfQ6LtgBiw0SXffUrIAZbZLXHr7HNwAVr9Yi33HwC9gLb5hILMUYC1gwksrWlCEgXI'
# HEADERS = {
#     'Content-Type': 'application/json',
#     'Authorization': SONAR_TOKEN
# }
#
# # MikroTik SSH configuration
# MIKROTIK_HOST = '172.28.0.250'
# MIKROTIK_PORT = 22
# MIKROTIK_USERNAME = 'admin'
# MIKROTIK_PASSWORD = 'Blam317OnTheR@1n'
#
# # Mapping of nodes to account group IDs (adjust as needed)
# node_to_group = {
#     "Node_1": 2,
#     "Node_2": 3,
#     "Node_3": 4,
#     "Node_4": 5,
#     "Node_5": 6,
#     "Node_6": 7,
#     "Node_7": 8,
#     "Node_8": 9,
#     "Node_9": 10,
#     "Node_10": 11,
#     "Node_11": 12,
#     "Node_12": 13,
#     "Node_13": 14,
#     "Node_14": 15,
#     "Node_15": 16,
#     "Node_16": 17,
#     "Node_17": 18,
#     "Node_18": 19,
#     "Node_19": 20,
#     "Node_20": 21,
#     "Node_21": 27,
#     "Node_22": 22,
#     "Node_23": 23,
#     "Node_24": 24,
#     "Node_F": 25,
#     "PSB": 62,
#     "200k": 61,
#     "Crary_St_Apartments": 26
# }
#
# #-----------------------
# # GraphQL Queries/Mutations with Pagination
# #-----------------------
#
# # Paginated query to get accounts with their MAC addresses from Sonar
# query_accounts_mac_paginated = """
# query($paginator: Paginator) {
#   accounts(paginator: $paginator) {
#     entities {
#       id
#       radius_accounts {
#         entities {
#           username
#         }
#       }
#     }
#     page_info {
#       page
#       total_pages
#       total_count
#       records_per_page
#     }
#   }
# }
# """
#
# # Paginated query to fetch all accounts and their group assignments
# query_all_accounts_paginated = """
# query($paginator: Paginator) {
#   accounts(paginator: $paginator) {
#     entities {
#       id
#       account_groups {
#         entities {
#           id
#         }
#       }
#     }
#     page_info {
#       page
#       total_pages
#       total_count
#       records_per_page
#     }
#   }
# }
# """
#
# # Mutation to update account groups
# mutation_update = """
# mutation UpdateAccountGroups($id: Int64Bit!, $input: UpdateAccountMutationInput!) {
#   updateAccount(id: $id, input: $input) {
#     id
#     account_groups {
#       entities {
#         id
#         name
#       }
#     }
#   }
# }
# """
#
# #-----------------------
# # Functions for Sonar API
# #-----------------------
#
# def normalize_mac(mac):
#     """Normalize MAC addresses to uppercase with colons."""
#     return mac.upper().replace('-', ':').strip()
#
# def fetch_sonar_accounts():
#     """Fetch all accounts with MAC addresses from Sonar using pagination."""
#     all_entities = []
#     page = 1
#     records_per_page = 10000
#     while True:
#         variables = {"paginator": {"page": page, "records_per_page": records_per_page}}
#         response = requests.post(SONAR_URL, headers=HEADERS, json={'query': query_accounts_mac_paginated, 'variables': variables})
#         if response.status_code != 200:
#             print(f"HTTP Error fetching Sonar accounts: {response.status_code}")
#             return None
#         data = response.json()
#         if 'errors' in data:
#             print(f"GraphQL Error: {data['errors']}")
#             return None
#         accounts_data = data["data"]["accounts"]
#         entities = accounts_data["entities"]
#         all_entities.extend(entities)
#         page_info = accounts_data["page_info"]
#         print(f"Fetched page {page} of {page_info['total_pages']} (records: {len(entities)})")
#         if page >= page_info["total_pages"]:
#             break
#         page += 1
#     # Return data in the same structure as expected by build_account_mac_map
#     return {"data": {"accounts": {"entities": all_entities}}}
#
# def build_account_mac_map(data):
#     """Build a mapping of normalized MAC address to account ID from Sonar data."""
#     mac_to_account = {}
#     try:
#         accounts = data["data"]["accounts"]["entities"]
#         for account in accounts:
#             account_id = account["id"]
#             radius_accounts = account.get("radius_accounts", {}).get("entities", [])
#             if radius_accounts:
#                 mac = normalize_mac(radius_accounts[0].get("username", ""))
#                 if mac:
#                     mac_to_account[mac] = account_id
#     except Exception as e:
#         print(f"Error building account MAC map: {e}")
#     return mac_to_account
#
# def fetch_current_account_groups():
#     """Fetch all accounts and their group assignments from Sonar using pagination."""
#     all_entities = []
#     page = 1
#     records_per_page = 10000
#     while True:
#         variables = {"paginator": {"page": page, "records_per_page": records_per_page}}
#         response = requests.post(SONAR_URL, headers=HEADERS, json={'query': query_all_accounts_paginated, 'variables': variables})
#         if response.status_code != 200:
#             print(f"HTTP Error fetching account groups: {response.status_code}")
#             return None
#         data = response.json()
#         if 'errors' in data:
#             print(f"GraphQL Error: {data['errors']}")
#             return None
#         accounts_data = data["data"]["accounts"]
#         entities = accounts_data["entities"]
#         all_entities.extend(entities)
#         page_info = accounts_data["page_info"]
#         print(f"Fetched groups page {page} of {page_info['total_pages']} (records: {len(entities)})")
#         if page >= page_info["total_pages"]:
#             break
#         page += 1
#     return {"data": {"accounts": {"entities": all_entities}}}
#
# def build_account_group_map(data):
#     """Build a mapping of account ID to list of group IDs."""
#     account_groups_map = {}
#     try:
#         accounts = data["data"]["accounts"]["entities"]
#         for account in accounts:
#             acc_id = account["id"]
#             groups = account.get("account_groups", {}).get("entities", [])
#             group_ids = [int(group["id"]) for group in groups if "id" in group]
#             account_groups_map[acc_id] = group_ids
#     except Exception as e:
#         print(f"Error building account groups map: {e}")
#     return account_groups_map
#
# def update_account_group(account_id, account_group_id):
#     """Update an account's group assignment via Sonar API."""
#     variables = {
#         "id": account_id,
#         "input": {
#             "account_group_ids": [account_group_id]
#         }
#     }
#     try:
#         response = requests.post(SONAR_URL, headers=HEADERS, json={'query': mutation_update, 'variables': variables})
#         if response.status_code == 200:
#             response_json = response.json()
#             # Debug: print full response for inspection
#             print(f"Response for account {account_id} update:", json.dumps(response_json, indent=2))
#             if 'errors' in response_json:
#                 print(f"GraphQL Error for account {account_id}: {response_json['errors']}")
#             else:
#                 print(f"Successfully updated account {account_id} to group {account_group_id}")
#         else:
#             print(f"HTTP Error {response.status_code} for account {account_id}: {response.text}")
#     except requests.exceptions.RequestException as e:
#         print(f"Request error while updating account {account_id}: {e}")
#
# #-----------------------
# # Functions for MikroTik DHCP Data via SSH
# #-----------------------
#
# def fetch_mikrotik_dhcp_leases():
#     """Connect via SSH to the MikroTik router and fetch DHCP lease information."""
#     leases_output = ""
#     try:
#         ssh = paramiko.SSHClient()
#         ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
#         ssh.connect(MIKROTIK_HOST, port=MIKROTIK_PORT, username=MIKROTIK_USERNAME, password=MIKROTIK_PASSWORD,
#                     look_for_keys=False)
#         command = "ip dhcp-server lease print proplist=mac-address,agent-circuit-id"
#         stdin, stdout, stderr = ssh.exec_command(command)
#         leases_output = stdout.read().decode('utf-8')
#         ssh.close()
#     except Exception as e:
#         print(f"SSH error fetching DHCP leases: {e}")
#     return leases_output
#
# def parse_dhcp_leases(output):
#     """
#     Parse the MikroTik DHCP lease output and return a mapping of normalized MAC address to node.
#     Example line:
#       0 R 78:9A:18:4A:A0:BD Node_12-Switch_3-Port_12
#     We extract the MAC address and, from the agent-circuit-id, take the portion before the first '-' as the node.
#     """
#     mac_to_node = {}
#     lines = output.splitlines()
#     for line in lines:
#         # Skip header lines or empty lines
#         if not line.strip() or line.startswith("Flags:") or line.startswith("#"):
#             continue
#         parts = line.split()
#         # Expect at least 4 parts: index, flags, MAC, agent-circuit-id
#         if len(parts) >= 4:
#             mac = normalize_mac(parts[2])
#             agent_circuit = parts[3]
#             # Extract the node from agent-circuit-id (portion before the first hyphen)
#             node = agent_circuit.split('-')[0].strip()
#             mac_to_node[mac] = node
#     return mac_to_node
#
# #-----------------------
# # Main Process
# #-----------------------
#
# def main():
#     # Step 1: Fetch Sonar accounts with MAC addresses (all pages)
#     sonar_data = fetch_sonar_accounts()
#     if sonar_data is None:
#         print("Failed to fetch Sonar accounts.")
#         return
#     mac_to_account = build_account_mac_map(sonar_data)
#     print(f"Fetched {len(mac_to_account)} accounts from Sonar.")
#
#     # Step 2: Fetch current account groups from Sonar (all pages)
#     groups_data = fetch_current_account_groups()
#     if groups_data is None:
#         print("Failed to fetch current account groups.")
#         return
#     account_groups_map = build_account_group_map(groups_data)
#
#     # Step 3: Fetch DHCP lease data from the MikroTik router via SSH
#     dhcp_output = fetch_mikrotik_dhcp_leases()
#     if not dhcp_output:
#         print("Failed to fetch DHCP lease data.")
#         return
#     mac_to_node = parse_dhcp_leases(dhcp_output)
#     print(f"Fetched {len(mac_to_node)} DHCP leases.")
#
#     # Step 4: Map Sonar accounts to nodes using MAC addresses
#     account_node_mapping = {}
#     for mac, account_id in mac_to_account.items():
#         if mac in mac_to_node:
#             account_node_mapping[account_id] = mac_to_node[mac]
#     print(f"Mapping found for {len(account_node_mapping)} accounts based on MAC addresses.")
#
#     # Step 5: For each mapped account, check current groups and update if necessary
#     for account_id, node in account_node_mapping.items():
#         # Skip update if account is already in Crary St Apartments (group id 26)
#         current_groups = account_groups_map.get(account_id, [])
#         if 26 in current_groups:
#             print(f"Skipping account {account_id} (already in Crary St Apartments).")
#             continue
#
#         # Check if node has a valid mapping to a group ID
#         if node in node_to_group:
#             group_id = node_to_group[node]
#             update_account_group(account_id, group_id)
#         else:
#             print(f"No valid group mapping for account {account_id} with node {node}.")
#
# if __name__ == "__main__":
#     main()
