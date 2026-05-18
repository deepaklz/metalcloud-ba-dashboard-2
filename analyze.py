import pandas as pd
import numpy as np
import json

data_dir = 'data-zoho'

# ---- Main Deals dataset ----
deals_df = pd.read_excel(f'{data_dir}/Deals.xlsx')
deals_df['Closing Date'] = pd.to_datetime(deals_df['Closing Date'], errors='coerce')
deals_df['Created Time'] = pd.to_datetime(deals_df['Created Time'], errors='coerce')

closed_won = deals_df[deals_df['Stage']=='Closed Won'].copy()
closed_lost = deals_df[deals_df['Stage']=='Closed Lost'].copy()

# Monthly revenue from Closing Date
monthly_rev = closed_won.groupby(closed_won['Closing Date'].dt.to_period('M'))['Amount'].sum()
print('Monthly Closed Won Revenue (last 12 months):')
print(monthly_rev.tail(12).to_string())

# Outstanding amounts
out_amt = deals_df['Outstanding Amount'].dropna().sum()
print(f'\nTotal Outstanding: Rs {out_amt:,.0f}')

# Sales cycle
avg_cycle = deals_df['Sales Cycle Duration'].dropna().mean()
print(f'Avg Sales Cycle Duration: {avg_cycle:.1f} days')

# Win Rate
total_closed = len(closed_won) + len(closed_lost)
win_rate = len(closed_won) / total_closed * 100 if total_closed else 0
print(f'Win Rate: {win_rate:.1f}% ({len(closed_won)} won / {total_closed} closed)')

# On-time completion
otc_df = pd.read_excel(f'{data_dir}/On Time Completion.xlsx')
print('\nOn Time Completion - Stage breakdown:')
print(otc_df['Stage'].value_counts().head(12).to_string())
print('\nCurrent State:')
print(otc_df['Current State'].value_counts().head(8).to_string())

# Parse total time for OTC - check format
print('\nSample Total Time values:')
print(otc_df['Total Time'].head(10).to_string())
