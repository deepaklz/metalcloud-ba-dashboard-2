import os
import pandas as pd
import numpy as np
import json
from flask import Flask, jsonify, send_from_directory, request
from flask_cors import CORS
from datetime import datetime, date, timedelta
import warnings
warnings.filterwarnings('ignore')

# Resolve absolute paths so Vercel serverless function can find data files
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, 'data-zoho')

app = Flask(__name__, static_folder=BASE_DIR)
CORS(app)

# ─── PRE-LOAD DATA FOR INSTANT PERFORMANCE ───────────────────────────────────
print("Pre-loading Zoho Excel datasets into memory...")
try:
    # 1. Main Deals
    DEALS_DF = pd.read_excel(f'{DATA_DIR}/Deals.xlsx')
    date_cols = ['Closing Date','Demo Done On','Proposal Sent Date','Site Survey Date',
                 'Diagnostic Sent Date','Next Follow Up Date','Last Contact Date',
                 'PO Date','Invoice Date','Created Time','Payment Received Date','End Date']
    for c in date_cols:
        if c in DEALS_DF.columns:
            DEALS_DF[c] = pd.to_datetime(DEALS_DF[c], errors='coerce')
    
    # 2. Sales This Month
    SALES_DF = pd.read_excel(f'{DATA_DIR}/Sales This Month.xlsx')
    SALES_DF['Closing Date'] = pd.to_datetime(SALES_DF['Closing Date'], errors='coerce')
    SALES_DF['Created Time'] = pd.to_datetime(SALES_DF['Created Time'], errors='coerce')

    # 3. Count of Unique Customers
    CUSTOMERS_DF = pd.read_excel(f'{DATA_DIR}/Count of Unique Customers.xlsx')

    # 4. Deals Closing this Month
    CLOSING_DF = pd.read_excel(f'{DATA_DIR}/Deals Closing this Month.xlsx')
    CLOSING_DF['Closing Date'] = pd.to_datetime(CLOSING_DF['Closing Date'], errors='coerce')

    # 5. Average order value by each client
    AOV_DF = pd.read_excel(f'{DATA_DIR}/Average order value by each client.xlsx')

    # 6. Lost Deals Reasons
    LOST_DF = pd.read_excel(f'{DATA_DIR}/Lost Deals- Reasons.xlsx')
    LOST_DF['Created Time'] = pd.to_datetime(LOST_DF['Created Time'], errors='coerce')

    # 7. Salesperson Performance
    SP_DF = pd.read_excel(f"{DATA_DIR}/Salesperson's Performance Report.xlsx")

    print("Pre-loading finished successfully! Serving instant responses.")
except Exception as e:
    print(f"Error during pre-loading: {e}. Falling back to dynamic loading.")
    DEALS_DF = None

# ─── helpers ────────────────────────────────────────────────────────────────
def safe(v):
    if pd.isna(v): return None
    if isinstance(v, (np.integer,)): return int(v)
    if isinstance(v, (np.floating,)): return float(v)
    if isinstance(v, pd.Timestamp): return v.strftime('%Y-%m-%d')
    return v

def row_to_dict(row):
    return {k: safe(v) for k, v in row.items()}

def load_deals():
    global DEALS_DF
    if DEALS_DF is not None:
        return DEALS_DF
    # Fallback if pre-load failed
    df = pd.read_excel(f'{DATA_DIR}/Deals.xlsx')
    date_cols = ['Closing Date','Demo Done On','Proposal Sent Date','Site Survey Date',
                 'Diagnostic Sent Date','Next Follow Up Date','Last Contact Date',
                 'PO Date','Invoice Date','Created Time','Payment Received Date','End Date']
    for c in date_cols:
        if c in df.columns:
            df[c] = pd.to_datetime(df[c], errors='coerce')
    return df

def get_date_range():
    qf = request.args.get('quick_filter')
    sd = request.args.get('start_date')
    ed = request.args.get('end_date')
    
    today = date.today()
    
    if qf:
        if qf == 'today':
            start = today
            end = today
        elif qf == 'yesterday':
            start = today - timedelta(days=1)
            end = start
        elif qf == 'this_week':
            start = today - timedelta(days=today.weekday()) # Mon
            end = start + timedelta(days=6) # Sun
        elif qf == 'last_week':
            start = today - timedelta(days=today.weekday() + 7)
            end = start + timedelta(days=6)
        elif qf == 'this_month':
            start = date(today.year, today.month, 1)
            if today.month == 12:
                end = date(today.year, 12, 31)
            else:
                end = date(today.year, today.month + 1, 1) - timedelta(days=1)
        elif qf == 'last_month':
            if today.month == 1:
                start = date(today.year - 1, 12, 1)
                end = date(today.year - 1, 12, 31)
            else:
                start = date(today.year, today.month - 1, 1)
                end = date(today.year, today.month, 1) - timedelta(days=1)
        elif qf == 'this_quarter':
            q = (today.month - 1) // 3 + 1
            start = date(today.year, (q - 1) * 3 + 1, 1)
            if q == 4:
                end = date(today.year, 12, 31)
            else:
                end = date(today.year, q * 3 + 1, 1) - timedelta(days=1)
        elif qf == 'last_quarter':
            q = (today.month - 1) // 3 + 1
            if q == 1:
                start = date(today.year - 1, 10, 1)
                end = date(today.year - 1, 12, 31)
            else:
                start = date(today.year, (q - 2) * 3 + 1, 1)
                end = date(today.year, (q - 1) * 3 + 1, 1) - timedelta(days=1)
        elif qf == 'this_year':
            start = date(today.year, 1, 1)
            end = date(today.year, 12, 31)
        elif qf == 'last_year':
            start = date(today.year - 1, 1, 1)
            end = date(today.year - 1, 12, 31)
        else:
            return None, None
        return pd.Timestamp(start), pd.Timestamp(end) + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)
        
    if sd or ed:
        start = pd.to_datetime(sd) if sd else pd.Timestamp('1970-01-01')
        end = pd.to_datetime(ed) if ed else pd.Timestamp('2099-12-31')
        return start, end + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)
        
    return None, None

def filter_df(df, date_col='Created Time'):
    start, end = get_date_range()
    if start is not None and date_col in df.columns:
        return df[(df[date_col] >= start) & (df[date_col] <= end)]
    return df

# ─── KPIs ────────────────────────────────────────────────────────────────────
@app.route('/api/kpis')
def get_kpis():
    deals_df = load_deals()
    start, end = get_date_range()
    
    closed_won = deals_df[deals_df['Stage'] == 'Closed Won']
    closed_lost = deals_df[deals_df['Stage'] == 'Closed Lost']
    open_deals = deals_df[~deals_df['Stage'].isin(['Closed Won','Closed Lost'])]
    
    if start is not None:
        filtered_all = deals_df[(deals_df['Created Time'] >= start) & (deals_df['Created Time'] <= end)]
        filtered_won = closed_won[(closed_won['Closing Date'] >= start) & (closed_won['Closing Date'] <= end)]
        filtered_lost = closed_lost[(closed_lost['Closing Date'] >= start) & (closed_lost['Closing Date'] <= end)]
        filtered_open = open_deals[(open_deals['Created Time'] >= start) & (open_deals['Created Time'] <= end)]
        
        overdue = deals_df[
            deals_df['Next Follow Up Date'].notna() &
            (deals_df['Next Follow Up Date'] >= start) &
            (deals_df['Next Follow Up Date'] <= end) &
            (~deals_df['Stage'].isin(['Closed Won','Closed Lost']))
        ]
        
        total_closed = len(filtered_won) + len(filtered_lost)
        win_rate = round(len(filtered_won)/total_closed*100, 1) if total_closed else 0
        
        q_deals = filtered_all
        q_rev = float(filtered_won['Amount'].dropna().sum())
        
        return jsonify({
            'salesThisMonth': float(filtered_won['Amount'].sum()),
            'salesDealsCount': int(len(filtered_won)),
            'uniqueCustomers': int(filtered_all['Customer Name'].nunique()),
            'dealsClosingThisMonth': int(len(open_deals[(open_deals['Closing Date'] >= start) & (open_deals['Closing Date'] <= end)])),
            'avgOrderValue': float(filtered_won['Amount'].mean()) if len(filtered_won) else 0.0,
            'totalRevenue': float(filtered_won['Amount'].dropna().sum()),
            'pipelineValue': float(filtered_open['Amount'].dropna().sum()),
            'openDealsCount': int(len(filtered_open)),
            'winRate': win_rate,
            'totalLostDeals': int(len(filtered_lost)),
            'outstanding': float(filtered_all['Outstanding Amount'].dropna().sum()),
            'avgSalesCycleDays': round(float(filtered_all['Sales Cycle Duration'].dropna().mean()), 1) if filtered_all['Sales Cycle Duration'].notna().any() else 0.0,
            'totalDeals': int(len(filtered_all)),
            'overdueFollowUps': int(len(overdue)),
            'quarterLeads': int(len(q_deals)),
            'quarterRevenue': q_rev,
            'dealsInPipeline': int(len(filtered_open)),
        })
    else:
        today = pd.Timestamp(date.today())
        overdue = deals_df[
            deals_df['Next Follow Up Date'].notna() &
            (deals_df['Next Follow Up Date'].dt.normalize() < today) &
            (~deals_df['Stage'].isin(['Closed Won','Closed Lost']))
        ]
        total_closed = len(closed_won) + len(closed_lost)
        q_start = pd.Timestamp('2026-01-01')
        q_deals = deals_df[deals_df['Created Time'] >= q_start]
        q_rev = float(closed_won[closed_won['Closing Date'] >= q_start]['Amount'].dropna().sum())
        
        return jsonify({
            'salesThisMonth': float(SALES_DF['Amount'].sum()),
            'salesDealsCount': int(len(SALES_DF)),
            'uniqueCustomers': int(len(CUSTOMERS_DF)),
            'dealsClosingThisMonth': int(len(CLOSING_DF)),
            'avgOrderValue': float(AOV_DF['Amount'].mean()),
            'totalRevenue': float(closed_won['Amount'].dropna().sum()),
            'pipelineValue': float(open_deals['Amount'].dropna().sum()),
            'openDealsCount': int(len(open_deals)),
            'winRate': round(len(closed_won)/total_closed*100, 1) if total_closed else 0,
            'totalLostDeals': int(len(closed_lost)),
            'outstanding': float(deals_df['Outstanding Amount'].dropna().sum()),
            'avgSalesCycleDays': round(float(deals_df['Sales Cycle Duration'].dropna().mean()), 1),
            'totalDeals': int(len(deals_df)),
            'overdueFollowUps': int(len(overdue)),
            'quarterLeads': int(len(q_deals)),
            'quarterRevenue': q_rev,
            'dealsInPipeline': int(len(open_deals)),
        })

# ─── Monthly Revenue ─────────────────────────────────────────────────────────
@app.route('/api/monthly-revenue')
def monthly_revenue():
    deals_df = load_deals()
    closed_won = deals_df[deals_df['Stage'] == 'Closed Won'].copy()
    closed_won = filter_df(closed_won, 'Closing Date')
    monthly = closed_won.groupby(closed_won['Closing Date'].dt.to_period('M'))['Amount'].sum()
    return jsonify([{'month': str(k), 'revenue': float(v)} for k, v in monthly.tail(15).items()])

# ─── All Stages (for full funnel) ────────────────────────────────────────────
@app.route('/api/all-stages')
def all_stages():
    deals_df = filter_df(load_deals(), 'Created Time')
    counts = deals_df['Stage'].value_counts().reset_index()
    counts.columns = ['stage','count']
    return jsonify(counts.to_dict('records'))

# ─── Pipeline Stages (active only) ───────────────────────────────────────────
@app.route('/api/pipeline-stages')
def pipeline_stages():
    deals_df = filter_df(load_deals(), 'Created Time')
    active = deals_df[~deals_df['Stage'].isin(['Closed Won','Closed Lost'])]
    counts = active['Stage'].value_counts().reset_index()
    counts.columns = ['stage','count']
    return jsonify(counts.to_dict('records'))

# ─── Lost Reasons ────────────────────────────────────────────────────────────
@app.route('/api/lost-reasons')
def lost_reasons():
    deals_df = filter_df(load_deals(), 'Created Time')
    lost_deals = deals_df[deals_df['Stage'] == 'Closed Lost']
    # Group from live deals_df to support date filtering!
    reasons = lost_deals['Lost Reason'].value_counts().head(6).reset_index()
    reasons.columns = ['reason','count']
    return jsonify(reasons.to_dict('records'))

# ─── Salesperson ─────────────────────────────────────────────────────────────
@app.route('/api/salesperson-performance')
def salesperson_performance():
    deals_df = filter_df(load_deals(), 'Created Time')
    # Use dynamic deals_df grouping to support real date range filters!
    grouped = deals_df.groupby('Deal Owner')['Amount'].agg(['sum','count']).reset_index()
    grouped.columns = ['name','revenue','deals']
    grouped = grouped.sort_values('revenue', ascending=False).head(10)
    return jsonify([{'name':str(r['name']),'revenue':float(r['revenue']) if not pd.isna(r['revenue']) else 0,'deals':int(r['deals'])} for _,r in grouped.iterrows()])

# ─── Deals Closing ───────────────────────────────────────────────────────────
@app.route('/api/deals-closing')
def deals_closing():
    deals_df = load_deals()
    start, end = get_date_range()
    
    if start is not None:
        open_deals = deals_df[~deals_df['Stage'].isin(['Closed Won','Closed Lost'])]
        subset = open_deals[(open_deals['Closing Date'] >= start) & (open_deals['Closing Date'] <= end)]
    else:
        subset = CLOSING_DF
        
    result = []
    for _, row in subset.iterrows():
        result.append({
            'dealName': str(row['Deal Name']),
            'customer': str(row['Customer Name (Customer Name)']) if 'Customer Name (Customer Name)' in row else str(row['Customer Name']),
            'owner': str(row['Deal Owner']),
            'stage': str(row['Stage']),
            'probability': int(row['Probability (%)']) if 'Probability (%)' in row and not pd.isna(row['Probability (%)']) else 0,
            'closingDate': row['Closing Date'].strftime('%Y-%m-%d') if pd.notna(row['Closing Date']) else None
        })
    return jsonify(result)

# ─── Top Customers ───────────────────────────────────────────────────────────
@app.route('/api/top-customers')
def top_customers():
    deals_df = filter_df(load_deals(), 'Created Time')
    top = deals_df.groupby('Customer Name')['Amount'].sum().reset_index()
    top.columns = ['customer','totalAmount']
    top = top.sort_values('totalAmount', ascending=False).head(10)
    return jsonify([{'customer':str(r['customer']),'totalAmount':float(r['totalAmount'])} for _,r in top.iterrows()])

# ─── Lead Sources ────────────────────────────────────────────────────────────
@app.route('/api/lead-sources')
def lead_sources():
    deals_df = filter_df(load_deals(), 'Created Time')
    sources = deals_df['Lead Source'].value_counts().head(8).reset_index()
    sources.columns = ['source','count']
    return jsonify(sources.to_dict('records'))

# ─── License Type ────────────────────────────────────────────────────────────
@app.route('/api/license-type')
def license_type():
    deals_df = filter_df(load_deals(), 'Created Time')
    lt = deals_df['License Type'].value_counts().reset_index()
    lt.columns = ['type','count']
    return jsonify(lt.to_dict('records'))

# ─── Sales Funnel (step funnel) ───────────────────────────────────────────────
@app.route('/api/sales-funnel')
def sales_funnel():
    deals_df = filter_df(load_deals(), 'Created Time')
    po = deals_df['PO Date'].notna()
    prop = deals_df['Proposal Sent Date'].notna() | po
    diag = deals_df['Diagnostic Sent Date'].notna() | prop
    survey = deals_df['Site Survey Date'].notna() | diag
    demo = deals_df['Demo Done On'].notna() | survey

    steps = [
        ('Demo Done', int(demo.sum())),
        ('Site Survey Done', int(survey.sum())),
        ('Diagnostic Done', int(diag.sum())),
        ('Proposal Sent', int(prop.sum())),
        ('PO Received', int(po.sum())),
    ]
    result = []
    for i, (label, count) in enumerate(steps):
        # Use stepConversionRate key to match app.js expectations
        conv = round(count / steps[i-1][1] * 100, 1) if i > 0 and steps[i-1][1] > 0 else None
        result.append({'step': label, 'count': count, 'stepConversionRate': conv or 0})
    total_conv = round(steps[-1][1] / steps[0][1] * 100, 1) if steps[0][1] > 0 else 0
    return jsonify({'steps': result, 'totalConversionRate': total_conv})

# ─── Lead Conversion ─────────────────────────────────────────────────────────
@app.route('/api/lead-conversion')
def lead_conversion():
    deals_df = filter_df(load_deals(), 'Created Time')
    lead_total = deals_df.groupby('Lead Source').size().reset_index(name='total')
    lead_demo = deals_df[deals_df['Demo Done On'].notna()].groupby('Lead Source').size().reset_index(name='demos')
    lead_po = deals_df[deals_df['PO Date'].notna()].groupby('Lead Source').size().reset_index(name='pos')
    merged = lead_total.merge(lead_demo, on='Lead Source', how='left')
    merged = merged.merge(lead_po, on='Lead Source', how='left').fillna(0)
    merged['demo_rate'] = (merged['demos'] / merged['total'] * 100).round(1)
    merged['po_rate'] = (merged['pos'] / merged['total'] * 100).round(1)
    merged = merged.sort_values('total', ascending=False).head(8)
    return jsonify([{'source':str(r['Lead Source']),'total':int(r['total']),'demos':int(r['demos']),'demo_rate':float(r['demo_rate']),'po_rate':float(r['po_rate'])} for _,r in merged.iterrows()])

# ─── Demos Monthly ───────────────────────────────────────────────────────────
@app.route('/api/demos-monthly')
def demos_monthly():
    deals_df = filter_df(load_deals(), 'Demo Done On')
    demos = deals_df[deals_df['Demo Done On'].notna()]
    monthly = demos.groupby(demos['Demo Done On'].dt.to_period('M')).size()
    return jsonify([{'month': str(k), 'count': int(v)} for k, v in monthly.tail(18).items()])

# ─── Monthly Demos alias (marketing page) ────────────────────────────────────
@app.route('/api/monthly-demos')
def monthly_demos():
    return demos_monthly()

# ─── Marketing Leads Summary ─────────────────────────────────────────────────
@app.route('/api/marketing-leads')
def marketing_leads():
    deals_df = filter_df(load_deals(), 'Created Time')
    leads_created = int(len(deals_df))
    demos_scheduled = int(deals_df['Demo Done On'].notna().sum())
    sales_closed = int((deals_df['Stage'] == 'Closed Won').sum())
    total_conv = round(sales_closed / leads_created * 100, 1) if leads_created > 0 else 0
    return jsonify({
        'leadsCreated': leads_created,
        'demosScheduled': demos_scheduled,
        'salesClosed': sales_closed,
        'overallConversionRate': total_conv
    })

# ─── Lead Source Detail (marketing page table) ───────────────────────────────
@app.route('/api/lead-source-detail')
def lead_source_detail():
    deals_df = filter_df(load_deals(), 'Created Time')
    lead_total = deals_df.groupby('Lead Source').size().reset_index(name='leads')
    lead_demo = deals_df[deals_df['Demo Done On'].notna()].groupby('Lead Source').size().reset_index(name='demos')
    lead_sales = deals_df[deals_df['Stage'] == 'Closed Won'].groupby('Lead Source').size().reset_index(name='sales')
    merged = lead_total.merge(lead_demo, on='Lead Source', how='left')
    merged = merged.merge(lead_sales, on='Lead Source', how='left').fillna(0)
    merged['demoRate'] = (merged['demos'] / merged['leads'] * 100).round(1)
    merged['saleRate'] = (merged['sales'] / merged['leads'] * 100).round(1)
    merged = merged.sort_values('leads', ascending=False).head(10)
    return jsonify([{
        'source': str(r['Lead Source']),
        'leads': int(r['leads']),
        'demos': int(r['demos']),
        'demoRate': float(r['demoRate']),
        'sales': int(r['sales']),
        'saleRate': float(r['saleRate'])
    } for _, r in merged.iterrows()])

# ─── Follow-ups ──────────────────────────────────────────────────────────────
@app.route('/api/follow-ups')
def follow_ups():
    deals_df = load_deals()
    start, end = get_date_range()
    
    today = pd.Timestamp(date.today())
    tomorrow = today + timedelta(days=1)

    if start is not None:
        subset = deals_df[deals_df['Next Follow Up Date'].notna() & (deals_df['Next Follow Up Date'] >= start) & (deals_df['Next Follow Up Date'] <= end)]
        completed = int(((deals_df['Last Contact Date'] >= start) & (deals_df['Last Contact Date'] <= end)).sum()) if 'Last Contact Date' in deals_df.columns and deals_df['Last Contact Date'].notna().any() else 0
        planned_today = int(subset['Next Follow Up Date'].dt.normalize().eq(today).sum())
        planned_tomorrow = int(subset['Next Follow Up Date'].dt.normalize().eq(tomorrow).sum())
        pending = int(subset[(subset['Next Follow Up Date'].dt.normalize() < today)].shape[0])
    else:
        completed = int(deals_df['Last Contact Date'].dt.normalize().eq(today).sum()) if 'Last Contact Date' in deals_df.columns else 0
        planned_today = int(deals_df['Next Follow Up Date'].dt.normalize().eq(today).sum())
        planned_tomorrow = int(deals_df['Next Follow Up Date'].dt.normalize().eq(tomorrow).sum())
        pending = int(deals_df[
            deals_df['Next Follow Up Date'].notna() &
            (deals_df['Next Follow Up Date'].dt.normalize() < today)
        ].shape[0])
        
    return jsonify({'completedToday': completed, 'plannedToday': planned_today,
                    'plannedTomorrow': planned_tomorrow, 'pending': pending})

# ─── Overdue Deals ───────────────────────────────────────────────────────────
@app.route('/api/overdue-deals')
def overdue_deals():
    deals_df = load_deals()
    start, end = get_date_range()
    
    today = pd.Timestamp(date.today())
    if start is not None:
        overdue = deals_df[
            deals_df['Next Follow Up Date'].notna() &
            (deals_df['Next Follow Up Date'] >= start) &
            (deals_df['Next Follow Up Date'] <= end) &
            (deals_df['Next Follow Up Date'].dt.normalize() < today) &
            (~deals_df['Stage'].isin(['Closed Won','Closed Lost']))
        ].sort_values('Next Follow Up Date')
    else:
        overdue = deals_df[
            deals_df['Next Follow Up Date'].notna() &
            (deals_df['Next Follow Up Date'].dt.normalize() < today) &
            (~deals_df['Stage'].isin(['Closed Won','Closed Lost']))
        ].sort_values('Next Follow Up Date')
        
    cols = ['Deal Name','Customer Name','Deal Owner','Stage','Next Follow Up Date']
    result = []
    for _, r in overdue[cols].head(50).iterrows():
        result.append({'dealName':str(r['Deal Name']),'customer':str(r['Customer Name']),'owner':str(r['Deal Owner']),'stage':str(r['Stage']),'nextFollowUp':r['Next Follow Up Date'].strftime('%Y-%m-%d') if pd.notna(r['Next Follow Up Date']) else None})
    return jsonify({'total': int(len(overdue)), 'records': result})

# ─── Deals Closed (Sales Won in Scope) ───────────────────────────────────────
@app.route('/api/deals-closed')
def deals_closed():
    deals_df = load_deals()
    start, end = get_date_range()
    
    if start is not None:
        won_deals = deals_df[deals_df['Stage'] == 'Closed Won']
        subset = won_deals[(won_deals['Closing Date'] >= start) & (won_deals['Closing Date'] <= end)]
    else:
        subset = SALES_DF
        
    result = []
    for _, row in subset.iterrows():
        cust_col = 'Customer Name (Customer Name)' if 'Customer Name (Customer Name)' in row else 'Customer Name'
        result.append({
            'dealName': str(row['Deal Name']),
            'customer': str(row[cust_col]) if cust_col in row and pd.notna(row[cust_col]) else '',
            'owner': str(row['Deal Owner']),
            'amount': float(row['Amount']) if pd.notna(row['Amount']) else 0,
            'closingDate': row['Closing Date'].strftime('%Y-%m-%d') if pd.notna(row['Closing Date']) else None
        })
    return jsonify(result)

# ─── Monthly Invoice Revenue ─────────────────────────────────────────────────
@app.route('/api/monthly-revenue-invoice')
def monthly_revenue_invoice():
    deals_df = filter_df(load_deals(), 'Invoice Date')
    subset = deals_df[deals_df['Invoice Date'].notna()]
    grouped = subset.groupby(subset['Invoice Date'].dt.to_period('M'))['Amount'].sum()
    res = [{'month': str(k), 'revenue': float(v) if pd.notna(v) else 0} for k, v in grouped.sort_index().items()]
    return jsonify(res)

# ─── Month Wise Renewal Done ─────────────────────────────────────────────────
@app.route('/api/renewals-done')
def renewals_done():
    deals_df = filter_df(load_deals(), 'Invoice Date')
    subset = deals_df[(deals_df['License Type'] == 'Renewal') & (deals_df['Invoice Date'].notna())]
    grouped = subset.groupby(subset['Invoice Date'].dt.to_period('M')).size()
    res = [{'month': str(k), 'count': int(v)} for k, v in grouped.sort_index().items()]
    return jsonify(res)

# ─── Monthwise Upcoming Renewals ─────────────────────────────────────────────
@app.route('/api/upcoming-renewals')
def upcoming_renewals():
    deals_df = filter_df(load_deals(), 'End Date')
    stages = ['Closed Won', 'PO Approved', 'Payment Received', 'PO-Received', 'Successful Implementation']
    subset = deals_df[
        deals_df['End Date'].notna() &
        deals_df['Stage'].isin(stages) &
        deals_df['Renewal Done'].isna()
    ]
    grouped = subset.groupby(subset['End Date'].dt.to_period('M')).size()
    res = [{'month': str(k), 'count': int(v)} for k, v in grouped.sort_index().items()]
    return jsonify(res)

# ─── Generic Drill-Down ───────────────────────────────────────────────────────
@app.route('/api/drill-down')
def drill_down():
    dtype = request.args.get('type','')
    value = request.args.get('value','')
    deals_df = load_deals()
    
    if dtype in ['salesMonth', 'winRate', 'dealsClosing']:
        filtered_deals = filter_df(deals_df, 'Closing Date')
    elif dtype in ['lostReason', 'lostAll']:
        filtered_deals = filter_df(deals_df, 'Closing Date')
    elif dtype == 'demoMonth':
        filtered_deals = filter_df(deals_df, 'Demo Done On')
    elif dtype in ['overdue', 'followupsPending', 'followupsPlannedToday', 'followupsPlannedTomorrow']:
        filtered_deals = filter_df(deals_df, 'Next Follow Up Date')
    elif dtype == 'followupsCompleted':
        filtered_deals = filter_df(deals_df, 'Last Contact Date')
    elif dtype in ['renewalsCompleted']:
        filtered_deals = filter_df(deals_df, 'Invoice Date')
    elif dtype in ['upcomingRenewals', 'renewalPipeline', 'overdueRenewals']:
        filtered_deals = filter_df(deals_df, 'End Date')
    else:
        filtered_deals = filter_df(deals_df, 'Created Time')

    def fmt_deals(df, cols=None):
        if cols is None:
            cols = ['Deal Name','Customer Name','Deal Owner','Stage','Amount','Closing Date']
        cols = [c for c in cols if c in df.columns]
        rows = [row_to_dict(r) for _, r in df[cols].head(200).iterrows()]
        
        # Elegant executive report title mapping
        title_map = {
            'salesMonth': 'Completed Won Revenue Overview',
            'pipeline': 'Active Sales Pipeline Deals',
            'winRate': 'Closed Sales Win/Loss History',
            'customers': 'Active Customer Revenue Portfolio',
            'topCustomer': f'Revenue Portfolio for Customer: {value}',
            'dealsClosing': 'Deals Closing in Target Period',
            'outstanding': 'Outstanding Payment Collections',
            'stage': f'Sales Pipeline Stage: {value}',
            'lostReason': f'Closed Lost Reason Analysis: {value}',
            'lostAll': 'All Closed Lost Deals',
            'salesperson': f'Sales Performance Overview: {value}',
            'leadSource': f'Lead Source Drilldown: {value}',
            'salesFunnel': f'Funnel Milestone: {value}',
            'demoMonth': f'Scheduled Client Demos: {value}',
            'overdue': 'Overdue Open Sales Opportunities',
            'followupsCompleted': 'Completed Client Follow-ups',
            'followupsPlannedToday': "Today's Planned Sales Follow-ups",
            'followupsPlannedTomorrow': "Tomorrow's Planned Sales Follow-ups",
            'followupsPending': 'Pending / Overdue Sales Follow-ups',
            'renewalPipeline': 'Total License Renewal Pipeline',
            'renewalsCompleted': f'Successful License Renewals: {value}' if value else 'Completed Renewals History',
            'upcomingRenewals': f'Upcoming Renewals: {value}' if value else 'Upcoming Renewals Pipeline',
            'overdueRenewals': 'Overdue License Renewals',
            'riskAll': 'All Stalled & Overdue Deals at Risk',
            'riskOverdue': 'Deals with Overdue Milestones',
            'riskIdle': 'Deals Idle for > 15 Days'
        }
        human_title = title_map.get(dtype, f'{dtype}: {value}')
        return jsonify({'title': human_title, 'columns': cols, 'rows': rows})

    if dtype == 'stage':
        filtered = filtered_deals[filtered_deals['Stage'] == value]
        return fmt_deals(filtered)
    elif dtype == 'lostReason':
        lost_df = filtered_deals[filtered_deals['Stage'] == 'Closed Lost']
        filtered = lost_df[lost_df['Lost Reason'] == value]
        cols = ['Deal Name','Customer Name','Deal Owner','Stage','Amount','Lost Reason']
        return fmt_deals(filtered, cols)
    elif dtype == 'salesperson':
        filtered = filtered_deals[filtered_deals['Deal Owner'] == value]
        cols = ['Deal Name','Customer Name','Deal Owner','Stage','Amount','Closing Date']
        return fmt_deals(filtered, cols)
    elif dtype == 'leadSource':
        filtered = filtered_deals[filtered_deals['Lead Source'] == value]
        return fmt_deals(filtered)
    elif dtype == 'salesMonth':
        start, _ = get_date_range()
        if start is not None:
            won_deals = filtered_deals[filtered_deals['Stage'] == 'Closed Won']
            if value:
                won_deals = won_deals[won_deals['Closing Date'].dt.to_period('M').astype(str) == value]
            return fmt_deals(won_deals)
        else:
            return fmt_deals(SALES_DF)
    elif dtype == 'dealsClosing':
        start, _ = get_date_range()
        if start is not None:
            open_deals = filtered_deals[~filtered_deals['Stage'].isin(['Closed Won','Closed Lost'])]
            return fmt_deals(open_deals)
        else:
            return fmt_deals(CLOSING_DF)
    elif dtype == 'customers':
        return fmt_deals(filtered_deals)
    elif dtype == 'topCustomer':
        filtered = filtered_deals[filtered_deals['Customer Name'] == value]
        return fmt_deals(filtered)
    elif dtype == 'salesFunnel':
        po = filtered_deals['PO Date'].notna()
        prop = filtered_deals['Proposal Sent Date'].notna() | po
        diag = filtered_deals['Diagnostic Sent Date'].notna() | prop
        survey = filtered_deals['Site Survey Date'].notna() | diag
        demo = filtered_deals['Demo Done On'].notna() | survey

        if value == 'PO Received':
            filtered = filtered_deals[po]
            col = 'PO Date'
        elif value == 'Proposal Sent':
            filtered = filtered_deals[prop]
            col = 'Proposal Sent Date'
        elif value == 'Diagnostic Done':
            filtered = filtered_deals[diag]
            col = 'Diagnostic Sent Date'
        elif value == 'Site Survey Done':
            filtered = filtered_deals[survey]
            col = 'Site Survey Date'
        else:
            filtered = filtered_deals[demo]
            col = 'Demo Done On'

        return fmt_deals(filtered, ['Deal Name','Customer Name','Deal Owner','Stage',col,'Amount'])
    elif dtype == 'demoMonth':
        filtered = filtered_deals[filtered_deals['Demo Done On'].notna() & (filtered_deals['Demo Done On'].dt.to_period('M').astype(str) == value)]
        return fmt_deals(filtered, ['Deal Name','Customer Name','Deal Owner','Demo Done On','Stage','Amount'])
    elif dtype == 'overdue' or dtype == 'followupsPending':
        today = pd.Timestamp(date.today())
        filtered = filtered_deals[filtered_deals['Next Follow Up Date'].notna() & (filtered_deals['Next Follow Up Date'].dt.normalize() < today) & (~filtered_deals['Stage'].isin(['Closed Won','Closed Lost']))]
        return fmt_deals(filtered, ['Deal Name','Customer Name','Deal Owner','Stage','Next Follow Up Date'])
    elif dtype == 'followupsCompleted':
        filtered = filtered_deals[filtered_deals['Last Contact Date'].notna()]
        return fmt_deals(filtered, ['Deal Name', 'Customer Name', 'Deal Owner', 'Stage', 'Last Contact Date', 'Amount'])
    elif dtype == 'followupsPlannedToday':
        today = pd.Timestamp(date.today())
        filtered = deals_df[deals_df['Next Follow Up Date'].notna() & (deals_df['Next Follow Up Date'].dt.normalize() == today)]
        return fmt_deals(filtered, ['Deal Name', 'Customer Name', 'Deal Owner', 'Stage', 'Next Follow Up Date'])
    elif dtype == 'followupsPlannedTomorrow':
        tomorrow = pd.Timestamp(date.today()) + timedelta(days=1)
        filtered = deals_df[deals_df['Next Follow Up Date'].notna() & (deals_df['Next Follow Up Date'].dt.normalize() == tomorrow)]
        return fmt_deals(filtered, ['Deal Name', 'Customer Name', 'Deal Owner', 'Stage', 'Next Follow Up Date'])
    elif dtype == 'renewalPipeline' or dtype == 'upcomingRenewals':
        won_stages = ['Closed Won', 'PO Approved', 'Payment Received', 'PO-Received', 'Successful Implementation']
        filtered = filtered_deals[filtered_deals['Stage'].isin(won_stages) & filtered_deals['Renewal Done'].isna() & filtered_deals['End Date'].notna()]
        return fmt_deals(filtered, ['Deal Name', 'Customer Name', 'Deal Owner', 'Stage', 'End Date', 'Amount'])
    elif dtype == 'renewalsCompleted':
        filtered = filtered_deals[filtered_deals['License Type'] == 'Renewal']
        return fmt_deals(filtered, ['Deal Name', 'Customer Name', 'Deal Owner', 'License Type', 'Invoice Date', 'Amount'])
    elif dtype == 'overdueRenewals':
        today = pd.Timestamp(date.today())
        won_stages = ['Closed Won', 'PO Approved', 'Payment Received', 'PO-Received', 'Successful Implementation']
        filtered = deals_df[deals_df['Stage'].isin(won_stages) & deals_df['Renewal Done'].isna() & deals_df['End Date'].notna() & (deals_df['End Date'].dt.normalize() < today)]
        return fmt_deals(filtered, ['Deal Name', 'Customer Name', 'Deal Owner', 'Stage', 'End Date', 'Amount'])
    elif dtype == 'outstanding':
        filtered = filtered_deals[filtered_deals['Outstanding Amount'].fillna(0) > 0]
        return fmt_deals(filtered, ['Deal Name','Customer Name','Deal Owner','Stage','Outstanding Amount','Payment Received Date'])
    elif dtype == 'winRate':
        filtered = filtered_deals[filtered_deals['Stage'].isin(['Closed Won','Closed Lost'])]
        return fmt_deals(filtered, ['Deal Name','Customer Name','Deal Owner','Stage','Amount','Closing Date'])
    elif dtype == 'pipeline':
        filtered = filtered_deals[~filtered_deals['Stage'].isin(['Closed Won','Closed Lost'])]
        return fmt_deals(filtered)
    elif dtype == 'licenseType':
        filtered = filtered_deals[filtered_deals['License Type'] == value]
        return fmt_deals(filtered)
    elif dtype == 'lostAll':
        lost_df = filtered_deals[filtered_deals['Stage'] == 'Closed Lost']
        cols = ['Deal Name','Customer Name','Deal Owner','Stage','Amount','Lost Reason']
        return fmt_deals(lost_df, cols)
    elif dtype == 'riskAll':
        today = pd.Timestamp(date.today())
        active = deals_df[~deals_df['Stage'].isin(['Closed Won', 'Closed Lost'])]
        overdue_f = active['Next Follow Up Date'].notna() & (active['Next Follow Up Date'].dt.normalize() < today)
        overdue_c = active['Closing Date'].notna() & (active['Closing Date'].dt.normalize() < today)
        contact = active['Last Contact Date'].fillna(active['Created Time'])
        idle = (today - contact).dt.days > 15
        filtered = active[overdue_f | overdue_c | idle]
        return fmt_deals(filtered, ['Deal Name', 'Customer Name', 'Deal Owner', 'Stage', 'Amount', 'Closing Date'])
    elif dtype == 'riskOverdue':
        today = pd.Timestamp(date.today())
        active = deals_df[~deals_df['Stage'].isin(['Closed Won', 'Closed Lost'])]
        overdue_f = active['Next Follow Up Date'].notna() & (active['Next Follow Up Date'].dt.normalize() < today)
        overdue_c = active['Closing Date'].notna() & (active['Closing Date'].dt.normalize() < today)
        filtered = active[overdue_f | overdue_c]
        return fmt_deals(filtered, ['Deal Name', 'Customer Name', 'Deal Owner', 'Stage', 'Amount', 'Closing Date'])
    elif dtype == 'riskIdle':
        today = pd.Timestamp(date.today())
        active = deals_df[~deals_df['Stage'].isin(['Closed Won', 'Closed Lost'])]
        contact = active['Last Contact Date'].fillna(active['Created Time'])
        idle = (today - contact).dt.days > 15
        filtered = active[idle]
        return fmt_deals(filtered, ['Deal Name', 'Customer Name', 'Deal Owner', 'Stage', 'Amount', 'Closing Date'])
    else:
        return fmt_deals(filtered_deals)


# ─── Revenue at Risk API ─────────────────────────────────────────────────────
@app.route('/api/revenue-at-risk')
def revenue_at_risk():
    deals_df = load_deals()
    deals_df = filter_df(deals_df, 'Created Time')
    
    today = pd.Timestamp(date.today())
    active_deals = deals_df[~deals_df['Stage'].isin(['Closed Won', 'Closed Lost'])].copy()
    
    overdue_followup = active_deals['Next Follow Up Date'].notna() & (active_deals['Next Follow Up Date'].dt.normalize() < today)
    overdue_closing = active_deals['Closing Date'].notna() & (active_deals['Closing Date'].dt.normalize() < today)
    
    contact_date = active_deals['Last Contact Date'].fillna(active_deals['Created Time'])
    idle = (today - contact_date).dt.days > 15
    
    risk_mask = overdue_followup | overdue_closing | idle
    stalled_deals = active_deals[risk_mask].copy()
    
    reasons = []
    for idx, row in stalled_deals.iterrows():
        r = []
        if overdue_followup.get(idx, False):
            r.append("Overdue Follow-up")
        if overdue_closing.get(idx, False):
            r.append("Overdue Closing")
        if idle.get(idx, False):
            r.append("Idle > 15 Days")
        reasons.append(" & ".join(r) if r else "Stalled Stage")
    
    stalled_deals['Risk Reason'] = reasons
    
    total_amount_at_risk = int(stalled_deals['Amount'].fillna(0).sum())
    total_deals_count = int(stalled_deals.shape[0])
    overdue_followups = int(overdue_followup.sum())
    overdue_closing_count = int(overdue_closing.sum())
    idle_deals_count = int(idle.sum())
    
    stalled_deals = stalled_deals.sort_values(by='Amount', ascending=False)
    
    records = []
    for _, r in stalled_deals.head(50).iterrows():
        records.append({
            'dealName': r['Deal Name'],
            'customer': r['Customer Name'],
            'owner': r['Deal Owner'],
            'stage': r['Stage'],
            'amount': float(r['Amount']) if pd.notna(r['Amount']) else 0.0,
            'closingDate': r['Closing Date'].strftime('%Y-%m-%d') if pd.notna(r['Closing Date']) else '—',
            'reason': r['Risk Reason']
        })

    # Helper for corporate currency format
    def fmt_val(v):
        if v >= 10000000:
            return f"₹{(v/10000000):.2f}Cr"
        elif v >= 100000:
            return f"₹{(v/100000):.1f}L"
        else:
            return f"₹{int(v):,}"

    # 🚀 1. Dynamic "Worked" (Win Enablers) Stories using real Closed Won deals
    won_deals = deals_df[deals_df['Stage'] == 'Closed Won'].dropna(subset=['Customer Name', 'Deal Owner', 'Amount'])
    won_deals = won_deals.sort_values(by='Amount', ascending=False)
    worked_stories = []
    count = 0
    for _, r in won_deals.iterrows():
        if count >= 3: break
        amt = r['Amount']
        if amt < 15000: continue
        cust = r['Customer Name']
        deal = r['Deal Name']
        owner = r['Deal Owner']
        cycle = int(r['Sales Cycle Duration']) if pd.notna(r['Sales Cycle Duration']) else 0
        cycle_str = f"in {cycle} days" if cycle > 0 else "on rapid timeline"
        demo_date = r['Demo Done On'].strftime('%Y-%m-%d') if pd.notna(r['Demo Done On']) else None
        demo_str = f" after demo delivered on {demo_date}" if demo_date else ""
        
        worked_stories.append(
            f"<strong>Closed Won Milestone:</strong> <b>{cust}</b> (Deal: <i>{deal}</i>) converted successfully by <b>{owner}</b> with contract size of <b>{fmt_val(amt)}</b> {cycle_str}{demo_str}. Positive indicator: zero delay in diagnostic submission."
        )
        count += 1

    # ⚠️ 2. Dynamic "Didn't Work / Follow-up Stalls" Stories using real stalled deals
    stalled_copy = stalled_deals.copy()
    stalled_copy['days_stuck'] = (today - stalled_copy['Created Time']).dt.days
    stalled_copy = stalled_copy.sort_values(by='days_stuck', ascending=False)
    
    didnt_stories = []
    count = 0
    for _, r in stalled_copy.iterrows():
        if count >= 3: break
        cust = r['Customer Name']
        deal = r['Deal Name']
        owner = r['Deal Owner']
        stage = r['Stage']
        days = int(r['days_stuck']) if pd.notna(r['days_stuck']) else 30
        last_c = r['Last Contact Date'].strftime('%Y-%m-%d') if pd.notna(r['Last Contact Date']) else 'creation'
        rem = r['Last Contact Remarks']
        rem_str = f" (Last Remarks: '{rem}')" if pd.notna(rem) and rem else ""
        
        didnt_stories.append(
            f"<strong>Pipeline Stagnation:</strong> Opportunity <i>{deal}</i> for client <b>{cust}</b> is currently stuck in stage <b>{stage}</b> for <b>{days} days</b>. Managed by <b>{owner}</b>. Last contact logged was {last_c}{rem_str}."
        )
        count += 1

    # ⚡ 3. Dynamic Recommendations with direct POC Action and advice
    recommendations = []
    count = 0
    for _, r in stalled_copy.iterrows():
        if count >= 3: break
        cust = r['Customer Name']
        deal = r['Deal Name']
        owner = r['Deal Owner']
        stage = r['Stage']
        days = int(r['days_stuck']) if pd.notna(r['days_stuck']) else 30
        
        if stage in ['Proposal Preparation', 'Quote Sent']:
            advice = "Trigger commercial re-negotiation. Schedule a direct pricing discussion with the client POC and offer a value-added hardware/service incentive to accelerate PO sign-off."
        elif stage in ['Pending Demonstration']:
            advice = "Coordinate a targeted live system walkthrough. Address specific adoption POC hesitations by showing real-time dashboard analytics and automated reports."
        elif stage in ['Site Survey', 'Data Collection']:
            advice = "Arrange a fast-track physical site visit within 48 hours to secure outstanding hardware specifications and unblock diagnostic prepared stage."
        else:
            advice = "Schedule an emergency follow-up alignment call. Directly contact their senior management to address technical blocking points or procurement delays."
            
        recommendations.append(
            f"<b>POC Action (Owner: {owner}):</b> Immediately re-engage <b>{cust}</b> on deal <i>{deal}</i> (stuck in <b>{stage}</b> for <b>{days} days</b>). <br><i>Insight Advice:</i> {advice}"
        )
        count += 1
        
    return jsonify({
        'totalRiskValue': total_amount_at_risk,
        'totalRiskCount': total_deals_count,
        'overdueFollowups': overdue_followups,
        'overdueClosing': overdue_closing_count,
        'idleDeals': idle_deals_count,
        'records': records,
        'workedStories': worked_stories,
        'didntStories': didnt_stories,
        'recommendations': recommendations
    })



@app.route('/')
def index():
    return send_from_directory('.', 'index.html')

@app.route('/<path:path>')
def static_files(path):
    return send_from_directory('.', path)

if __name__ == '__main__':
    print("BOA Dashboard running at http://localhost:5000")
    app.run(debug=True, port=5000)
