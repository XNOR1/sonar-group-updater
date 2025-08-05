import pandas as pd

# Load the first spreadsheet (Accounts and MACs)
df_accounts = pd.read_excel('Accounts_MACs.xlsx')  # Contains columns: Account, MAC

# Load the second spreadsheet (MAC addresses and nodes)
df_mac = pd.read_excel('mac_circuitID.xlsx')         # Contains columns: MAC, Node

# Standardize MAC address formats for both dataframes
# For example, convert to uppercase and replace '-' with ':'
df_accounts['MAC'] = df_accounts['MAC'].astype(str).str.upper().str.replace('-', ':')
df_mac['MAC'] = df_mac['MAC'].astype(str).str.upper().str.replace('-', ':')

# Merge the dataframes on the MAC column
# This will add the Node information to the accounts based on matching MAC addresses
df_merged = pd.merge(df_accounts, df_mac, on='MAC', how='left')

# df_merged now has Account, MAC, and Node columns
# You can review the merged data or export it to a new Excel file
df_merged.to_excel('Accounts_with_Node.xlsx', index=False)

print("Merge complete. Check the 'Accounts_with_Node.xlsx' file for results.")
