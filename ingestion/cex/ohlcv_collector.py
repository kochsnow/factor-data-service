#!/usr/bin/env python3
"""
OHLCV Data Collector using CCXT
Specialized collector for OHLCV (candlestick) data from centralized exchanges
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional

import ccxt
import pandas as pd
from clickhouse_connect import get_client

logger = logging.getLogger(__name__)


class OHLCVCollector:
    """
    OHLCV data collector using CCXT
    Collects candlestick data for technical analysis factors
    """
    
    def __init__(self, exchange_name: str = "binance", config: Optional[Dict] = None):
        """
        Initialize OHLCV collector
        
        Args:
            exchange_name: Exchange name (binance, okx, bybit, etc.)
            config: Additional configuration for exchange
        """
        self.exchange_name = exchange_name.lower()
        self.config = config or {}
        
        # Initialize exchange
        self.exchange = getattr(ccxt, self.exchange_name)(self.config)
        self.exchange.load_markets()
        
        # ClickHouse client
        self.ch_client = get_client(
            host=self.config.get('clickhouse_host', 'localhost'),
            port=self.config.get('clickhouse_port', 8123),
            username=self.config.get('clickhouse_user', 'default'),
            password=self.config.get('clickhouse_password', ''),
            database=self.config.get('clickhouse_database', 'default')
        )
        
        logger.info(f"Initialized OHLCV collector for {self.exchange_name}")
    
    def fetch_ohlcv(self, symbol: str, timeframe: str = '1h', limit: int = 1000, 
                    since: Optional[int] = None) -> List[List]:
        """
        Fetch OHLCV data for a symbol
        
        Args:
            symbol: Trading pair (e.g., 'BTC/USDT')
            timeframe: Timeframe (1m, 5m, 15m, 1h, 4h, 1d)
            limit: Number of candles to fetch
            since: Timestamp in milliseconds for start time
            
        Returns:
            List of OHLCV candles: [[timestamp, open, high, low, close, volume], ...]
        """
        try:
            ohlcv = self.exchange.fetch_ohlcv(symbol, timeframe, since, limit)
            logger.debug(f"Fetched {len(ohlcv)} OHLCV candles for {symbol} {timeframe}")
            return ohlcv
        except Exception as e:
            logger.error(f"Failed to fetch OHLCV for {symbol} {timeframe}: {e}")
            raise
    
    def fetch_historical_ohlcv(self, symbol: str, timeframe: str = '1h', 
                              days_back: int = 30) -> List[List]:
        """
        Fetch historical OHLCV data for multiple days
        
        Args:
            symbol: Trading pair
            timeframe: Timeframe
            days_back: Number of days to fetch
            
        Returns:
            List of OHLCV candles
        """
        try:
            since = int((datetime.now() - timedelta(days=days_back)).timestamp() * 1000)
            all_candles = []
            
            # Fetch in batches to handle API limits
            limit = 1000
            remaining_days = days_back
            
            while remaining_days > 0:
                batch_limit = min(limit, remaining_days * 24)  # 24 candles per day for 1h
                candles = self.fetch_ohlcv(symbol, timeframe, batch_limit, since)
                
                if not candles:
                    break
                    
                all_candles.extend(candles)
                remaining_days -= len(candles) // 24  # Approximate days processed
                
                # Update since to last candle timestamp
                since = candles[-1][0] + 3600000  # 1 hour in milliseconds
                
                # Rate limiting
                if remaining_days > 0:
                    asyncio.sleep(0.1)
            
            logger.info(f"Fetched total {len(all_candles)} historical OHLCV candles for {symbol}")
            return all_candles
            
        except Exception as e:
            logger.error(f"Failed to fetch historical OHLCV for {symbol}: {e}")
            raise
    
    def store_ohlcv_to_clickhouse(self, symbol: str, timeframe: str, ohlcv_data: List[List]) -> bool:
        """
        Store OHLCV data to ClickHouse
        """
        try:
            # 1. 严格按照 SQL Schema 的顺序定义列名
            column_names =[
                'ts', 'symbol', 'open', 'high', 'low', 'close', 
                'volume', 'exchange', 'timeframe', 'ingest_ts'
            ]
            
            # 2. 准备二维数组 (List of Lists/Tuples)，这是 clickhouse-connect 唯一支持的格式
            rows =[]
            for candle in ohlcv_data:
                timestamp, open_price, high_price, low_price, close_price, volume = candle
                
                row =[
                    datetime.fromtimestamp(timestamp / 1000),  # ts
                    symbol.replace('/', ''),                   # symbol
                    float(open_price),                         # open
                    float(high_price),                         # high
                    float(low_price),                          # low
                    float(close_price),                        # close
                    float(volume),                             # volume
                    self.exchange_name,                        # exchange
                    timeframe,                                 # timeframe
                    datetime.now()                             # ingest_ts
                ]
                rows.append(row)
            
            # 3. 显式指定 column_names 进行插入
            table_name = 'ods_market_klines'
            self.ch_client.insert(table_name, rows, column_names=column_names)
            
            logger.info(f"Stored {len(rows)} OHLCV records to ClickHouse for {symbol} {timeframe}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to store OHLCV to ClickHouse: {e}")
            return False
    def collect_and_store_ohlcv(self, symbol: str, timeframe: str = '1h', 
                               days_back: int = 7) -> bool:
        """
        Collect and store OHLCV data
        
        Args:
            symbol: Trading pair
            timeframe: Timeframe
            days_back: Number of days to collect
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Fetch OHLCV data
            ohlcv_data = self.fetch_historical_ohlcv(symbol, timeframe, days_back)
            
            if not ohlcv_data:
                logger.warning(f"No OHLCV data fetched for {symbol} {timeframe}")
                return False
            
            # Store to ClickHouse
            success = self.store_ohlcv_to_clickhouse(symbol, timeframe, ohlcv_data)
            
            if success:
                logger.info(f"Successfully collected and stored OHLCV data for {symbol} {timeframe}")
            
            return success
            
        except Exception as e:
            logger.error(f"Failed to collect and store OHLCV for {symbol}: {e}")
            return False


# Example usage
if __name__ == "__main__":
    # Initialize collector
    collector = OHLCVCollector("binance")
    
    # Collect OHLCV data for BTC/USDT
    success = collector.collect_and_store_ohlcv("BTC/USDT", "1h", days_back=7)
    
    if success:
        print("OHLCV data collection completed successfully")
    else:
        print("OHLCV data collection failed")
