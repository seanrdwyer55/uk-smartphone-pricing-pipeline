#!/usr/bin/env python
# coding: utf-8

# In[1]:

get_ipython().run_line_magic('pip', 'install azure-storage-blob')
get_ipython().run_line_magic('pip', 'install pandas')
get_ipython().run_line_magic('pip', 'install prophet')
get_ipython().run_line_magic('pip', 'install matplotlib')
get_ipython().run_line_magic('pip', 'install seaborn')
get_ipython().run_line_magic('pip', 'install scikit-learn')
get_ipython().run_line_magic('pip', 'install xgboost')
get_ipython().run_line_magic('pip', 'install python-dotenv')


# In[2]:

import io
import os
from dotenv import load_dotenv
from azure.storage.blob import BlobServiceClient
import pandas as pd
from prophet import Prophet
import matplotlib.pyplot as plt
import warnings
from sklearn.metrics import mean_squared_error, mean_absolute_error
import numpy as np
warnings.filterwarnings('ignore')

# Load Azure credentials from .env file (excluded from version control)
load_dotenv()
CONNECTION_STRING = os.getenv("AZURE_STORAGE_CONNECTION_STRING")

if not CONNECTION_STRING:
    raise ValueError(
        "AZURE_STORAGE_CONNECTION_STRING not found in environment. "
        "Copy .env.example to .env and add your connection string."
    )


# In[3]:

blob_service = BlobServiceClient.from_connection_string(CONNECTION_STRING)
container = blob_service.get_container_client("clean-data")
blob = container.get_blob_client("clean_data.csv")
data = blob.download_blob().readall()
df = pd.read_csv(io.BytesIO(data))


# In[4]:

# Clean
for col in df.columns:
    df[col] = df[col].astype(str).str.strip('"')

df['Timestamp'] = pd.to_datetime(df['Timestamp'].str.strip('"'), format='%Y%m%d_%H%M%S')
df['productPrice'] = df['productPrice'].str.replace('£', '', regex=False).str.replace('¬', '', regex=False)
df['productPrice'] = pd.to_numeric(df['productPrice'], errors='coerce')
df['productWasPrice'] = df['productWasPrice'].str.replace('£', '', regex=False).str.replace('¬', '', regex=False)
df['productWasPrice'] = pd.to_numeric(df['productWasPrice'], errors='coerce')
df['productName'] = df['productName'].str.strip()


# In[5]:

# Filter to one product
product_name = 'SIM Free Google Pixel 9 5G 128GB Mobile Phone - Obsidian'
retailer_name = 'Argos'
product_df = df[(df['productName'] == product_name) & (df['Retailer'] == retailer_name)].copy()
product_df = product_df[['Timestamp', 'productPrice']].dropna()
product_df.columns = ['ds', 'y']
product_df = product_df.sort_values('ds')
product_df = product_df.groupby('ds').agg({'y': 'mean'}).reset_index()


# In[6]:

# Resample to regular 9am/9pm schedule and forward fill gaps
product_df = product_df.set_index('ds')
new_index = pd.date_range(start=product_df.index.min().normalize() + pd.Timedelta(hours=9),
                           end=product_df.index.max(),
                           freq='12h')
product_df = product_df.reindex(new_index, method='nearest', tolerance=pd.Timedelta(hours=3))
product_df = product_df.ffill()
product_df = product_df.reset_index().rename(columns={'index': 'ds'})
product_df = product_df.dropna()

print(f"Data points after resampling: {len(product_df)}")


# In[7]:

# Add Easter promo regressor
product_df['easter_promo'] = product_df['ds'].apply(
    lambda x: 1 if pd.Timestamp('2026-03-26') <= x <= pd.Timestamp('2026-04-18') else 0
)


# In[8]:

# Prophet with Easter regressor
model = Prophet(daily_seasonality=False, weekly_seasonality=True, yearly_seasonality=False, changepoint_prior_scale=0.05)
model.add_regressor('easter_promo')
model.fit(product_df)

future = model.make_future_dataframe(periods=14, freq='12h')
future['easter_promo'] = future['ds'].apply(
    lambda x: 1 if pd.Timestamp('2026-03-26') <= x <= pd.Timestamp('2026-04-18') else 0
)
forecast = model.predict(future)

fig = model.plot(forecast)
plt.title(product_name + ' (Easter Regressor)')
plt.ylabel('Price (£)')
plt.xlabel('Date')
plt.tight_layout()
plt.show()


# In[9]:

merged_b = forecast[['ds', 'yhat']].merge(product_df, on='ds', how='inner')
rmse_b = np.sqrt(mean_squared_error(merged_b['y'], merged_b['yhat']))
mae_b = mean_absolute_error(merged_b['y'], merged_b['yhat'])
print(f"Easter Regressor - RMSE: £{rmse_b:.2f}, MAE: £{mae_b:.2f}")


# In[10]:

# Prophet baseline
model = Prophet(daily_seasonality=False, weekly_seasonality=True, yearly_seasonality=False, changepoint_prior_scale=0.05)
model.fit(product_df)

future = model.make_future_dataframe(periods=14, freq='12h')
forecast = model.predict(future)

fig = model.plot(forecast)
plt.title(product_name)
plt.ylabel('Price (£)')
plt.xlabel('Date')
plt.tight_layout()
plt.show()


# In[11]:

merged_a = forecast[['ds', 'yhat']].merge(product_df, on='ds', how='inner')
rmse_a = np.sqrt(mean_squared_error(merged_a['y'], merged_a['yhat']))
mae_a = mean_absolute_error(merged_a['y'], merged_a['yhat'])

print(f"Baseline         - RMSE: £{rmse_a:.2f}, MAE: £{mae_a:.2f}")
print(f"Easter Regressor - RMSE: £{rmse_b:.2f}, MAE: £{mae_b:.2f}")
print(f"RMSE improvement: £{rmse_a - rmse_b:.2f}")
print(f"MAE improvement:  £{mae_a - mae_b:.2f}")


# In[12]:

# Run Prophet across all product-retailer combinations with 30+ data points
results = []

counts = df.groupby(['productName', 'Retailer']).size().reset_index(name='data_points')
counts = counts[counts['data_points'] >= 30]
print(f"Total product-retailer combinations to model: {len(counts)}")

for i, row in counts.iterrows():
    product_name = row['productName']
    retailer = row['Retailer']
    
    try:
        prod_df = df[(df['productName'] == product_name) & (df['Retailer'] == retailer)].copy()
        prod_df = prod_df[['Timestamp', 'productPrice']].dropna()
        prod_df.columns = ['ds', 'y']
        prod_df = prod_df.sort_values('ds')
        prod_df = prod_df.groupby('ds').agg({'y': 'mean'}).reset_index()
        
        prod_df = prod_df.set_index('ds')
        new_index = pd.date_range(
            start=prod_df.index.min().normalize() + pd.Timedelta(hours=9),
            end=prod_df.index.max(),
            freq='12h'
        )
        prod_df = prod_df.reindex(new_index, method='nearest', tolerance=pd.Timedelta(hours=3))
        prod_df = prod_df.ffill()
        prod_df = prod_df.reset_index().rename(columns={'index': 'ds'})
        prod_df = prod_df.dropna()
        
        if len(prod_df) < 10:
            continue
        
        prod_df['easter_promo'] = prod_df['ds'].apply(
            lambda x: 1 if pd.Timestamp('2026-03-26') <= x <= pd.Timestamp('2026-04-18') else 0
        )
        
        model_a = Prophet(daily_seasonality=False, weekly_seasonality=True, yearly_seasonality=False, changepoint_prior_scale=0.05)
        model_a.fit(prod_df[['ds', 'y']])
        forecast_a = model_a.predict(prod_df[['ds']])
        merged_a = forecast_a[['ds', 'yhat']].merge(prod_df[['ds', 'y']], on='ds')
        rmse_a = np.sqrt(mean_squared_error(merged_a['y'], merged_a['yhat']))
        mae_a = mean_absolute_error(merged_a['y'], merged_a['yhat'])
        
        model_b = Prophet(daily_seasonality=False, weekly_seasonality=True, yearly_seasonality=False, changepoint_prior_scale=0.05)
        model_b.add_regressor('easter_promo')
        model_b.fit(prod_df)
        forecast_b = model_b.predict(prod_df[['ds', 'easter_promo']])
        merged_b = forecast_b[['ds', 'yhat']].merge(prod_df[['ds', 'y']], on='ds')
        rmse_b = np.sqrt(mean_squared_error(merged_b['y'], merged_b['yhat']))
        mae_b = mean_absolute_error(merged_b['y'], merged_b['yhat'])
        
        results.append({
            'product': product_name,
            'retailer': retailer,
            'data_points': len(prod_df),
            'avg_price': prod_df['y'].mean(),
            'baseline_rmse': rmse_a,
            'baseline_mae': mae_a,
            'easter_rmse': rmse_b,
            'easter_mae': mae_b,
            'rmse_improvement': rmse_a - rmse_b,
            'mae_improvement': mae_a - mae_b
        })
        
        print(f"✓ {retailer} | {product_name[:50]} | RMSE: £{rmse_a:.2f} → £{rmse_b:.2f}")
        
    except Exception as e:
        print(f"✗ {retailer} | {product_name[:50]} | Error: {e}")
        continue

results_df = pd.DataFrame(results)
print(f"\n{'='*60}")
print(f"Completed: {len(results_df)} models")
print(f"Average baseline RMSE: £{results_df['baseline_rmse'].mean():.2f}")
print(f"Average Easter RMSE: £{results_df['easter_rmse'].mean():.2f}")
print(f"Average improvement: £{results_df['rmse_improvement'].mean():.2f}")
print(f"\nProducts where Easter regressor helped: {(results_df['rmse_improvement'] > 0).sum()}/{len(results_df)}")

results_df.to_csv('prophet_results.csv', index=False)
print("\nSaved to prophet_results.csv")


# In[13]:

# Breakdown by retailer
print(f"Total models: {len(results_df)}")
print(f"Products with zero price change: {(results_df['baseline_rmse'] == 0).sum()}")
print(f"Products with price variation: {(results_df['baseline_rmse'] > 0).sum()}")
print(f"\nOf products with price variation:")
varying = results_df[results_df['baseline_rmse'] > 0]
print(f"  Easter helped: {(varying['rmse_improvement'] > 0).sum()}")
print(f"  Easter hurt: {(varying['rmse_improvement'] < 0).sum()}")
print(f"  No difference: {(varying['rmse_improvement'] == 0).sum()}")
print(f"\n  Avg baseline RMSE: £{varying['baseline_rmse'].mean():.2f}")
print(f"  Avg Easter RMSE: £{varying['easter_rmse'].mean():.2f}")
print(f"  Avg improvement: £{varying['rmse_improvement'].mean():.2f}")

print(f"\nBy retailer:")
print(varying.groupby('retailer')[['baseline_rmse', 'easter_rmse', 'rmse_improvement']].mean().round(2).to_string())


# In[14]:

argos_easter = df[(df['Retailer'] == 'Argos') & (df['productOffer'].str.contains('aster|EASTER', na=False, case=False))]
print(f"Argos Easter offer rows: {len(argos_easter)}")
print(argos_easter['productOffer'].unique())


# In[15]:

# Upload Prophet results to blob storage
results_df.to_csv('prophet_results.csv', index=False)

container = blob_service.get_container_client("prophet-outputs")

with open('prophet_results.csv', 'rb') as f:
    container.get_blob_client('prophet_results.csv').upload_blob(f, overwrite=True)

print("Uploaded to prophet-outputs container")


# In[16]:

import xgboost as xgb
from sklearn.model_selection import train_test_split


# In[17]:

# XGBoost feature engineering
xgb_df = df.copy()
xgb_df = xgb_df.dropna(subset=['productPrice'])
xgb_df = xgb_df[xgb_df['productPrice'] >= 50]

def get_brand(name):
    name = str(name).upper()
    if 'APPLE' in name or 'IPHONE' in name:
        return 'Apple'
    elif 'SAMSUNG' in name or 'GALAXY' in name:
        return 'Samsung'
    elif 'GOOGLE' in name or 'PIXEL' in name:
        return 'Google'
    return 'Other'

xgb_df['brand'] = xgb_df['productName'].apply(get_brand)

def get_storage(name):
    name = str(name).upper()
    for size in ['2TB', '1TB', '512GB', '256GB', '128GB', '64GB', '64 GB', '128 GB', '256 GB', '512 GB']:
        if size in name:
            return int(size.replace('TB', '000').replace('GB', ''))
    return 0

xgb_df['storage_gb'] = xgb_df['productName'].apply(get_storage)
xgb_df = xgb_df[xgb_df['storage_gb'] != 0].copy()
print(f"Rows after storage filter: {xgb_df.shape[0]}")

def get_product_key(name):
    name = str(name).upper()
    brand = get_brand(name)
    storage = get_storage(name)
    
    if 'IPHONE' in name:
        for model in ['17 PRO MAX', '17 PRO', '17E', '17', '16E', '16 PLUS', '16', '15 PRO MAX', '15 PRO', '15', '14 PRO MAX', '14 PRO', '14', '13', 'AIR']:
            if model in name:
                return f"{brand} iPhone {model} {storage}GB"
    elif 'GALAXY' in name:
        for model in ['S26 ULTRA', 'S26+', 'S26', 'S25 ULTRA', 'S25 FE', 'S25 EDGE', 'S25+', 'S25', 'A57', 'A56', 'A36', 'A26', 'A17', 'A16', 'Z FOLD7', 'Z FLIP7', 'Z FOLD6', 'Z FLIP6']: