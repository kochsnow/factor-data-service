#!/usr/bin/env python3
"""
Derivatives Data Collector using CCXT
Specialized collector for derivatives data (funding rates, open interest) from centralized exchanges
"""

import asyncio
import logging
from datetime import datetime
from typing import Dict, List, Optional

import ccxt
import pandas as pd
from clickhouse_connect import get_client

logger = logging.getLogger(__name__)


class DerivativesCollector:
    """
    Derivatives data collector using CCXT
    Collects funding rates, open interest, and other derivatives data for futures factors
    """
    
    def __init__(self, exchange_name: str = "binance", config: Optional[Dict] = None):
        """
        Initialize Derivatives collector
        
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
        
        logger.info(f"Initialized Derivatives collector for {self.exchange_name}")
    
    def fetch_funding_rate(self, symbol: str) -> Optional[Dict]:
        """
        Fetch funding rate for futures symbol
        
        Args:
            symbol: Futures trading pair (e.g., 'BTC/USDT')
            
        Returns:
            Funding rate data or None if not available
        """
        try:
            if hasattr(self.exchange, 'fetch_funding_rate'):
                funding_rate = self.exchange.fetch_funding_rate(symbol)
                logger.debug(f"Fetched funding rate for {symbol}: {funding_rate.get('fundingRate')}")
                return funding_rate
            else:
                logger.warning(f"Funding rate not supported for {self.exchange_name}")
                return None
        except Exception as e:
            logger.error(f"Failed to fetch funding rate for {symbol}: {e}")
            return None
    
    def fetch_open_interest(self, symbol: str) -> Optional[Dict]:
        """
        Fetch open interest for futures symbol
        
        Args:
            symbol: Futures trading pair (e.g., 'BTC/USDT')
            
        Returns:
            Open interest data or None if not available
        """
        try:
            if hasattr(self.exchange, 'fetch_open_interest'):
                open_interest = self.exchange.fetch_open_interest(symbol)
                logger.debug(f"Fetched open interest for {symbol}: {open_interest.get('openInterest')}")
                return open_interest
            else:
                logger.warning(f"Open interest not supported for {self.exchange_name}")
                return None
        except Exception as e:
            logger.error(f"Failed to fetch open interest for {symbol}: {e}")
            return None
    
    def fetch_mark_price(self, symbol: str) -> Optional[Dict]:
        """
        Fetch mark price for futures symbol
        
        Args:
            symbol: Futures trading pair (e.g., 'BTC/USDT')
            
        Returns:
            Mark price data or None if not available
        """
        try:
            if hasattr(self.exchange, 'fetch_mark_price'):
                mark_price = self.exchange.fetch_mark_price(symbol)
                logger.debug(f"Fetched mark price for {symbol}: {mark_price.get('markPrice')}")
                return mark_price
            else:
                logger.warning(f"Mark price not supported for {self.exchange_name}")
                return None
        except Exception as e:
            logger.error(f"Failed to fetch mark price for {symbol}: {e}")
            return None
    
    def fetch_funding_rates(self, symbols: List[str]) -> Dict[str, Dict]:
        """
        Fetch funding rates for multiple symbols
        
        Args:
            symbols: List of futures trading pairs
            
        Returns:
            Dictionary of funding rate data for each symbol
        """
        try:
            funding_rates = {}
            for symbol in symbols:
                funding_rate = self.fetch_funding_rate(symbol)
                if funding_rate:
                    funding_rates[symbol] = funding_rate
                
                # Rate limiting
                if symbols.index(symbol) < len(symbols) - 1:
                    asyncio.sleep(0.1)
            
            logger.info(f"Fetched funding rates for {len(funding_rates)} symbols")
            return funding_rates
            
        except Exception as e:
            logger.error(f"Failed to fetch multiple funding rates: {e}")
            return {}
    
    def fetch_open_interests(self, symbols: List[str]) -> Dict[str, Dict]:
        """
        Fetch open interest for multiple symbols
        
        Args:
            symbols: List of futures trading pairs
            
        Returns:
            Dictionary of open interest data for each symbol
        """
        try:
            open_interests = {}
            for symbol in symbols:
                open_interest = self.fetch_open_interest(symbol)
                if open_interest:
                    open_interests[symbol] = open_interest
                
                # Rate limiting
                if symbols.index(symbol) < len(symbols) - 1:
                    asyncio.sleep(0.1)
            
            logger.info(f"Fetched open interests for {len(open_interests)} symbols")
            return open_interests
            
        except Exception as e:
            logger.error(f"Failed to fetch multiple open interests: {e}")
            return {}
    
    def store_derivatives_to_clickhouse(self, symbol: str, funding_rate: Optional[Dict] = None, 
                                      open_interest: Optional[Dict] = None, 
                                      mark_price: Optional[Dict] = None) -> bool:
        """
        Store derivatives data to ClickHouse
        
        ⚠️ 必须严格遵循 ClickHouse 驱动的二维数组写入范式
        """
        try:
            # 1. 严格按照 SQL Schema 的顺序定义列名
            column_names = [
                'ts', 'symbol', 'funding_rate', 'open_interest', 'mark_price', 'index_price', 'exchange', 'ingest_ts'
            ]
            
            # 2. 准备二维数组 (List of Lists)，绝对不能用字典列表 [{...}]!
            timestamp = datetime.now()
            
            # Get values with defaults
            funding_rate_value = float(funding_rate.get('fundingRate', 0)) if funding_rate else 0.0
            open_interest_value = float(open_interest.get('openInterest', 0)) if open_interest else 0.0
            mark_price_value = float(mark_price.get('markPrice', 0)) if mark_price else 0.0
            index_price_value = float(mark_price.get('indexPrice', 0)) if mark_price else 0.0
            
            # Use funding rate timestamp if available, otherwise current time
            if funding_rate and funding_rate.get('timestamp'):
                data_timestamp = datetime.fromtimestamp(funding_rate.get('timestamp', 0) / 1000)
            else:
                data_timestamp = timestamp
            
            row = [
                data_timestamp,               # ts
                symbol.replace('/', ''),       # symbol
                funding_rate_value,           # funding_rate
                open_interest_value,           # open_interest
                mark_price_value,             # mark_price
                index_price_value,            # index_price
                self.exchange_name,            # exchange
                timestamp                     # ingest_ts
            ]
            
            # 3. 显式指定 column_names 进行插入
            table_name = 'ods_market_derivatives'
            self.ch_client.insert(table_name, [row], column_names=column_names)
            
            logger.info(f"Stored derivatives data to ClickHouse for {symbol}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to store derivatives to ClickHouse: {e}")
            return False
    
    def collect_and_store_derivatives(self, symbol: str) -> bool:
        """
        Collect and store derivatives data for a single symbol
        
        Args:
            symbol: Futures trading pair
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Fetch all data
            funding_rate = self.fetch_funding_rate(symbol)
            open_interest = self.fetch_open_interest(symbol)
            mark_price = self.fetch_mark_price(symbol)
            
            # Store to ClickHouse
            success = self.store_derivatives_to_clickhouse(symbol, funding_rate, open_interest, mark_price)
            
            if success:
                logger.info(f"Successfully collected and stored derivatives data for {symbol}")
            
            return success
            
        except Exception as e:
            logger.error(f"Failed to collect and store derivatives for {symbol}: {e}")
            return False
    
    def collect_and_store_derivatives_multiple(self, symbols: List[str]) -> bool:
        """
        Collect and store derivatives data for multiple symbols
        
        Args:
            symbols: List of futures trading pairs
            
        Returns:
            True if successful, False otherwise
        """
        try:
            success_count = 0
            
            # Fetch all data
            funding_rates = self.fetch_funding_rates(symbols)
            open_interests = self.fetch_open_interests(symbols)
            
            # Store each symbol's data
            for symbol in symbols:
                funding_rate = funding_rates.get(symbol)
                open_interest = open_interests.get(symbol)
                mark_price = self.fetch_mark_price(symbol)  # Fetch mark price individually
                
                if self.store_derivatives_to_clickhouse(symbol, funding_rate, open_interest, mark_price):
                    success_count += 1
                
                # Rate limiting
                if symbols.index(symbol) < len(symbols) - 1:
                    asyncio.sleep(0.1)
            
            logger.info(f"Successfully stored {success_count}/{len(symbols)} derivatives records")
            return success_count > 0  # Success if at least one record stored
            
        except Exception as e:
            logger.error(f"Failed to collect and store derivatives: {e}")
            return False
    
    def calculate_derivatives_factors(self, symbol: str) -> Dict:
        """
        Calculate derivatives-based factors
        
        Args:
            symbol: Futures trading pair
            
        Returns:
            Dictionary of calculated factors
        """
        try:
            funding_rate = self.fetch_funding_rate(symbol)
            open_interest = self.fetch_open_interest(symbol)
            mark_price = self.fetch_mark_price(symbol)
            
            # Get current price from ticker for comparison
            ticker = self.exchange.fetch_ticker(symbol) if hasattr(self.exchange, 'fetch_ticker') else None
            current_price = float(ticker.get('last', 0)) if ticker else 0
            
            factors = {}
            
            # Funding rate factors
            if funding_rate:
                factors['funding_rate_current'] = float(funding_rate.get('fundingRate', 0))
                factors['funding_rate_annualized'] = float(funding_rate.get('fundingRate', 0)) * 365 * 100
                factors['funding_rate_ma_8h'] = float(funding_rate.get('fundingRate', 0))  # Simplified
                factors['funding_signal'] = 1 if float(funding_rate.get('fundingRate', 0)) > 0 else -1
            
            # Open interest factors
            if open_interest:
                factors['open_interest_current'] = float(open_interest.get('openInterest', 0))
                factors['open_interest_momentum'] = float(open_interest.get('openInterest', 0))  # Simplified
                factors['oi_volume_ratio'] = float(open_interest.get('openInterest', 0)) / float(ticker.get('baseVolume', 1)) if ticker and ticker.get('baseVolume') else 0
                factors['oi_price_correlation'] = float(open_interest.get('openInterest', 0)) / current_price if current_price > 0 else 0
            
            # Futures premium factors
            if mark_price and current_price > 0:
                factors['futures_premium'] = (float(mark_price.get('markPrice', 0)) - current_price) / current_price * 100
                factors['basis_rate'] = (float(mark_price.get('markPrice', 0)) - float(mark_price.get('indexPrice', current_price))) / float(mark_price.get('indexPrice', current_price)) * 100
                factors['contango_backwardation'] = 1 if float(mark_price.get('markPrice', 0)) > float(mark_price.get('indexPrice', current_price)) else -1
            
            # Sentiment factors
            if funding_rate and open_interest:
                funding_rate_value = float(funding_rate.get('fundingRate', 0))
                open_interest_value = float(open_interest.get('openInterest', 0))
                
                factors['long_short_ratio'] = 1 + funding_rate_value * 100  # Simplified
                factors['leverage_ratio'] = open_interest_value / current_price if current_price > 0 else 0
                factors['market_sentiment'] = 1 if funding_rate_value > 0 else -1
            
            return factors
            
        except Exception as e:
            logger.error(f"Failed to calculate derivatives factors for {symbol}: {e}")
            return {}


# Example usage
if __name__ == "__main__":
    # Initialize collector
    collector = DerivativesCollector("binance")
    
    # Collect derivatives data for multiple symbols
    symbols = ["BTC/USDT", "ETH/USDT", "BNB/USDT"]
    success = collector.collect_and_store_derivatives(symbols)
    
    if success:
        print("Derivatives data collection completed successfully")
    else:
        print("Derivatives data collection failed")
