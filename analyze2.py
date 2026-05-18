import pandas as pd
import numpy as np
from datetime import datetime, date, timedelta

data_dir = 'data-zoho'
deals_df = pd.read_excel(f'{data_dir}/Deals.xlsx')

deals_df['Closing Date'] = pd.to_datetime(deals_df['Closing Date'], errors='coerce')
deals_df['Demo Done On'] = pd.to_datetime(deals_df['Demo Done On'], errors='coerce')
deals_df['Proposal Sent Date'] = pd.to_datetime(deals_df['Proposal Sent Date'], errors='coerce')
deals_df['Site Survey Date'] = pd.to_datetime(deals_df['Site Survey Date'], errors='coerce')
deals_df['Diagnostic Sent Date'] = pd.to_datetime(deals_df['Diagnostic Sent Date'], errors='coerce')
deals_df['Next Follow Up Date'] = pd.to_datetime(deals_df['Next Follow Up Date'], errors='coerce')
deals_df['Last Contact Date'] = pd.to_datetime(deals_df['Last Contact Date'], errors='coerce')
deals_df['PO Date'] = pd.to_datetime(deals_df['PO Date'], errors='coerce')

# Sales Funnel steps
demo_done = deals_df['Demo Done On'].notna().sum()
site_survey = deals_df['Site Survey Date'].notna().sum()
diag_done = deals_df['Diagnostic Sent Date'].notna().sum()
proposal_sent = deals_df['Proposal Sent Date'].notna().sum()
po_received = deals_df['PO Date'].notna().sum()

print(f"Sales Funnel:")
print(f"  Demo Done: {demo_done}")
print(f"  Site Survey: {site_survey}")
print(f"  Diagnostic Done: {diag_done}")
print(f"  Proposal Sent: {proposal_sent}")
print(f"  PO Received: {po_received}")
if demo_done > 0:
    print(f"  Conversion Rate (PO/Demo): {po_received/demo_done*100:.1f}%")

# Follow-ups
today = pd.Timestamp(date.today())
tomorrow = today + timedelta(days=1)

completed_today = deals_df['Last Contact Date'].dt.normalize().eq(today).sum()
planned_today = deals_df['Next Follow Up Date'].dt.normalize().eq(today).sum()
planned_tomorrow = deals_df['Next Follow Up Date'].dt.normalize().eq(tomorrow).sum()
pending = deals_df[deals_df['Next Follow Up Date'].dt.normalize() < today]['Next Follow Up Date'].notna().sum()

print(f"\nFollow-ups:")
print(f"  Today Completed: {completed_today}")
print(f"  Today Planned: {planned_today}")
print(f"  Tomorrow Planned: {planned_tomorrow}")
print(f"  Pending (Overdue): {pending}")

# Overdue deals sample
overdue = deals_df[
    (deals_df['Next Follow Up Date'].notna()) &
    (deals_df['Next Follow Up Date'].dt.normalize() < today) &
    (~deals_df['Stage'].isin(['Closed Won','Closed Lost']))
]
print(f"\nOverdue Open Deals: {len(overdue)}")
print(overdue[['Deal Name','Customer Name','Deal Owner','Next Follow Up Date','Stage']].head(5).to_string())

# Demos monthly
demos_monthly = deals_df[deals_df['Demo Done On'].notna()].groupby(deals_df['Demo Done On'].dt.to_period('M')).size()
print(f"\nMonthly Demos (last 18 months):")
print(demos_monthly.tail(18).to_string())

# Lead conversion: lead source → demo done
lead_demo = deals_df[deals_df['Demo Done On'].notna()].groupby('Lead Source').size().reset_index(name='demos')
lead_total = deals_df.groupby('Lead Source').size().reset_index(name='total')
lead_merged = lead_total.merge(lead_demo, on='Lead Source', how='left').fillna(0)
lead_merged['conversion'] = (lead_merged['demos']/lead_merged['total']*100).round(1)
lead_merged = lead_merged.sort_values('total', ascending=False).head(8)
print(f"\nLead Source Conversion:")
print(lead_merged.to_string())

# Quarter metrics
q_start = pd.Timestamp('2026-01-01')
q_leads = deals_df[deals_df['Created Time'] >= q_start] if 'Created Time' in deals_df.columns else pd.DataFrame()
deals_df['Created Time'] = pd.to_datetime(deals_df['Created Time'], errors='coerce')
q_leads = deals_df[deals_df['Created Time'] >= q_start]
q_rev = deals_df[(deals_df['Stage']=='Closed Won') & (deals_df['Closing Date'] >= q_start)]['Amount'].sum()
print(f"\nThis Quarter (Jan-May 2026):")
print(f"  Leads: {len(q_leads)}")
print(f"  Revenue: Rs {q_rev:,.0f}")
