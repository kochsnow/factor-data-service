#!/usr/bin/env python3
"""
Ticker Data Collector using CCXT
Specialized collector for ticker data from centralized exchanges
"""

import asyncio
import logging
from datetime import datetime
from typing import Dict, List, Optional

import ccxt
import pandas as pd
from clickhouse_connect import get_client

logger = logging.getLogger(__name__)


class TickerCollector:
    """
    Ticker data collector using CCXT
    Collects real-time ticker data for market microstructure factors
    """
    
    def __init__(self, exchange_name: str = "binance", config: Optional[Dict] = None):
        """
        Initialize Ticker collector
        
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
        
        logger.info(f"Initialized Ticker collector for {self.exchange_name}")
    
    def fetch_ticker(self, symbol: str) -> Dict:
        """
        Fetch ticker data for a symbol
        
        Args:
            symbol: Trading pair (e.g., 'BTC/USDT')
            
        Returns:
            Ticker data dictionary
        """
        try:
            ticker = self.exchange.fetch_ticker(symbol)
            logger.debug(f"Fetched ticker for {symbol}: {ticker['last']}")
            return ticker
        except Exception as e:
            logger.error(f"Failed to fetch ticker for {symbol}: {e}")
            raise
    
    def fetch_multiple_tickers(self, symbols: List[str]) -> Dict[str, Dict]:
        """
        Fetch ticker data for multiple symbols
        
        Args:
            symbols: List of trading pairs
            
        Returns:
            Dictionary of ticker data for each symbol
        """
        try:
            tickers = {}
            for symbol in symbols:
                ticker = self.fetch_ticker(symbol)
                tickers[symbol] = ticker
                
                # Rate limiting
                if symbols.index(symbol) < len(symbols) - 1:
                    asyncio.sleep(0.1)
            
            logger.info(f"Fetched tickers for {len(tickers)} symbols")
            return tickers
            
        except Exception as e:
            logger.error(f"Failed to fetch multiple tickers: {e}")
            raise
    
    def store_ticker_to_clickhouse(self, symbol: str, ticker_data: Dict) -> bool:
        """
        Store ticker data to ClickHouse
        
        ⚠️ 必须严格遵循 ClickHouse 驱动的二维数组写入范式
        """
        try:
            # 1. 严格按照 SQL Schema 的顺序定义列名
            column_names = [
                'ts', 'symbol', 'last_price', 'bid', 'ask', 'volume', 'quote_volume', 'exchange', 'ingest_ts'
            ]
            
            # 2. 准备二维数组 (List of Lists)，绝对不能用字典列表 [{...}]!
            row = [
                datetime.fromtimestamp(ticker_data['timestamp'] / 1000),  # ts
                symbol.replace('/', ''),                                      # symbol
                float(ticker_data['last']),                                 # last_price
                float(ticker_data['bid']),                                  # bid
                float(ticker_data['ask']),                                  # ask
                float(ticker_data['baseVolume']) if ticker_data.get('baseVolume') else 0.0,  # volume
                float(ticker_data['quoteVolume']) if ticker_data.get('quoteVolume') else 0.0,  # quote_volume
                self.exchange_name,                                         # exchange
                datetime.now()                                              # ingest_ts
            ]
            
            # 3. 显式指定 column_names 进行插入
            table_name = 'ods_market_tickers'
            self.ch_client.insert(table_name, [row], column_names=column_names)
            
            logger.info(f"Stored ticker data to ClickHouse for {symbol}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to store ticker to ClickHouse: {e}")
            return False
    
    def collect_and_store_ticker(self, symbol: str) -> bool:
        """
        Collect and store ticker data for a single symbol
        
        Args:
            symbol: Trading pair
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Fetch ticker data
            ticker_data = self.fetch_ticker(symbol)
            
            if not ticker_data:
                logger.warning(f"No ticker data fetched for {symbol}")
                return False
            
            # Store to ClickHouse
            success = self.store_ticker_to_clickhouse(symbol, ticker_data)
            
            if success:
                logger.info(f"Successfully collected and stored ticker data for {symbol}")
            
            return success
            
        except Exception as e:
            logger.error(f"Failed to collect and store ticker for {symbol}: {e}")
            return False
    
    def collect_and_store_tickers(self, symbols: List[str]) -> bool:
        """
        Collect and store ticker data for multiple symbols
        
        Args:
            symbols: List of trading pairs
            
        Returns:
            True if successful, False otherwise
        """
        try:
            success_count = 0
            
            # Fetch ticker data
            tickers = self.fetch_multiple_tickers(symbols)
            
            # Store each ticker
            for symbol, ticker_data in tickers.items():
                if self.store_ticker_to_clickhouse(symbol, ticker_data):
                    success_count += 1
            
            logger.info(f"Successfully stored {success_count}/{len(symbols)} ticker records")
            return success_count == len(symbols)
            
        except Exception as e:
            logger.error(f"Failed to collect and store tickers: {e}")
            return False
    
    def get_ticker_factors(self, symbol: str) -> Dict:
        """
        Calculate ticker-based factors
        
        Args:
            symbol: Trading pair
            
        Returns:
            Dictionary of calculated factors
        """
        try:
            ticker = self.fetch_ticker(symbol)
            
            factors = {
                # Price factors
                'price_momentum_1h': ticker.get('percentage', 0),
                'price_volatility_24h': (ticker.get('high', 0) - ticker.get('low', 0)) / ticker.get('open', 1),
                
                # Spread factors
                'bid_ask_spread': ticker.get('ask', 0) - ticker.get('bid', 0),
                'bid_ask_spread_pct': ((ticker.get('ask', 0) - ticker.get('bid', 0)) / ticker.get('bid', 1)) * 100,
                
                # Volume factors
                'volume_ratio': ticker.get('baseVolume', 0) / ticker.get('quoteVolume', 1),
                'volume_weighted_price': ticker.get('vwap', ticker.get('last', 0)),
                
                # Daily statistics
                'daily_range': ticker.get('high', 0) - ticker.get('low', 0),
                'daily_return': ticker.get('percentage', 0),
                'daily_volatility': (ticker.get('high', 0) - ticker.get('low', 0)) / ticker.get('open', 1)
            }
            
            return factors
            
        except Exception as e:
            logger.error(f"Failed to calculate ticker factors for {symbol}: {e}")
            return {}


# Example usage
if __name__ == "__main__":
    # Initialize collector
    collector = TickerCollector("binance")
    
    # Collect ticker data for multiple symbols
    symbols = ["BTC/USDT", "ETH/USDT", "BNB/USDT"]
    success = collector.collect_and_store_tickers(symbols)
    
    if success:
        print("Ticker data collection completed successfully")
    else:
        print("Ticker data collection failed")
