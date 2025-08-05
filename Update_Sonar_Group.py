import requests
import pandas as pd
import json

# Load the updated spreadsheet
file_path = 'Accounts_with_Node.xlsx'
df_updated = pd.read_excel(file_path)

# Replace with your Sonar GraphQL endpoint
url = 'https://marshallfibernet.sonar.software/api/graphql'

# Replace with your actual Bearer token from Sonar
headers = {
    'Content-Type': 'application/json',
    'Authorization': 'Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJSUzI1NiJ9.eyJhdWQiOiIxIiwianRpIjoiZDMwODU1MDE2MzgyMGYxMDNkMzNlOTdiYzJlMzAxMzc1NjA2NjcwNjAxODFjMmYxZGUxNGQ2NGQ1YzY4YTVhY2Y4ODhlMWY3MDlmY2I5MzkiLCJpYXQiOjE3MTE2NTg1MDMuNzM4NiwibmJmIjoxNzExNjU4NTAzLjczODYsImV4cCI6MjE0NTkxNjgwMC4wODI2LCJzdWIiOiIzIiwic2NvcGVzIjpbXX0.CoDQ9jTctvn3GN_UVnK4N4-FxrACMvAeshxaKO1pyCH715FW2Bb6I_ooK1rSoBExw7B8tHvuz-jC6X4jBCa9qkk_BaEn8ICf9vYcDD-tsASBfvlRcrfpmgw3Ag6wNzMp69mOHWWhkrw81mVuqbRpi-xuxlJcquOrLoXeo9pz7rt86wqD8JNJaQCF0PcOhDjydumC-mPsRFDn9kniniZAjgCI2POpYNU0sWjehzs03XhAfHJuTRsFN-KewVbuNNaQwjBN-paz4unnmGiHmNDBaSwUgl_xk03qn8QUAkj6yY2xiefPj5p2O1iccKe7iNp95tyGcw1zJKbI9kvWyDSPZXmqdi-SI3fTct8YonDokOsDiexS_bNusHcU9O0baiMQE16HdTPmir5P8KfIk8FczpQKga_jPBetibmF3kNa5WuCzuPBc0Rm8dclYpsOnQ8XwdH6WF3olBYX97QLYZfgriZWNBiLyjefU2O_Xk1tci2o1H7cLl0-KGCzH1ttk0fKbYskY8hWIIGqRDSI5HqpB4ocjFS2lOeRk17r-uHNALahno_aRliE3ey8VNWI9NEpAhHMrYMC8uTUxVTbLeBtGikhx3MyUaWoTZCHVenS5MfQ6LtgBiw0SXffUrIAZbZLXHr7HNwAVr9Yi33HwC9gLb5hILMUYC1gwksrWlCEgXI'
}

# GraphQL mutation string to update account groups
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

# GraphQL query string to retrieve all accounts and their groups
query_all_accounts = """
{
  accounts {
    entities {
      id
      account_groups {
        entities {
          id
        }
      }
    }
  }
}
"""

# Mapping of nodes to account group IDs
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
    "200k": 61,
    "Crary_St_Apartments": 26
}

def fetch_all_accounts():
    """Fetch all accounts and their group assignments."""
    try:
        response = requests.post(url, headers=headers, json={'query': query_all_accounts})
        if response.status_code == 200:
            return response.json()
        else:
            print(f"HTTP Error fetching accounts: {response.status_code}")
            return None
    except requests.exceptions.RequestException as e:
        print(f"Request error while fetching accounts: {e}")
        return None

def build_account_group_map(data):
    """Build a dictionary mapping account IDs to a list of group IDs."""
    account_groups_map = {}
    try:
        accounts = data["data"]["accounts"]["entities"]
        for account in accounts:
            acc_id = account["id"]  # account IDs come as strings
            groups = account.get("account_groups", {}).get("entities", [])
            group_ids = [int(group["id"]) for group in groups if "id" in group]
            account_groups_map[acc_id] = group_ids
    except Exception as e:
        print(f"Error building account groups map: {e}")
    return account_groups_map

def update_account_group(account_id, account_group_id):
    """Update the account's group assignment via GraphQL."""
    variables = {
        "id": account_id,
        "input": {
            "account_group_ids": [account_group_id]
        }
    }
    try:
        response = requests.post(url, headers=headers, json={'query': mutation_update, 'variables': variables})
        if response.status_code == 200:
            response_json = response.json()
            if 'errors' in response_json:
                print(f"GraphQL Error for account {account_id}: {response_json['errors']}")
            else:
                print(f"Successfully updated account {account_id} to group {account_group_id}")
                print(json.dumps(response_json, indent=2))
        else:
            print(f"HTTP Error {response.status_code} for account {account_id}: {response.text}")
    except requests.exceptions.RequestException as e:
        print(f"Request error while updating account {account_id}: {e}")

# Fetch all current account group assignments once
all_accounts_data = fetch_all_accounts()
account_groups_map = build_account_group_map(all_accounts_data) if all_accounts_data else {}

# Process each row in the spreadsheet
for index, row in df_updated.iterrows():
    # Convert account_id to string to match keys in account_groups_map
    account_id = str(row['Account']).strip()
    node = row['Node']

    # Check if the account already has group 26 (Crary St Apartments)
    current_groups = account_groups_map.get(account_id, [])
    if 26 in current_groups:
        print(f"Skipping account {account_id} because it is already assigned to Crary St Apartments (group id 26)")
        continue

    # If node is valid and mapped, perform the update
    if pd.notna(node) and node in node_to_group:
        account_group_id = node_to_group[node]
        update_account_group(account_id, account_group_id)
    else:
        print(f"No valid node mapping for account {account_id} (Node: {node})")
