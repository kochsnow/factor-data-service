#!/usr/bin/env python3
"""
Order Book Data Collector using CCXT
Specialized collector for order book data from centralized exchanges
"""

import asyncio
import logging
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import ccxt
import pandas as pd
from clickhouse_connect import get_client

logger = logging.getLogger(__name__)


class OrderBookCollector:
    """
    Order book data collector using CCXT
    Collects order book data for liquidity and market microstructure factors
    """
    
    def __init__(self, exchange_name: str = "binance", config: Optional[Dict] = None):
        """
        Initialize OrderBook collector
        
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
        
        logger.info(f"Initialized OrderBook collector for {self.exchange_name}")
    
    def fetch_order_book(self, symbol: str, limit: int = 20) -> Dict:
        """
        Fetch order book data for a symbol
        
        Args:
            symbol: Trading pair (e.g., 'BTC/USDT')
            limit: Number of bids/asks to fetch
            
        Returns:
            Order book data dictionary
        """
        try:
            order_book = self.exchange.fetch_order_book(symbol, limit)
            logger.debug(f"Fetched order book for {symbol}: {len(order_book['bids'])} bids, {len(order_book['asks'])} asks")
            return order_book
        except Exception as e:
            logger.error(f"Failed to fetch order book for {symbol}: {e}")
            raise
    
    def fetch_multiple_order_books(self, symbols: List[str], limit: int = 20) -> Dict[str, Dict]:
        """
        Fetch order book data for multiple symbols
        
        Args:
            symbols: List of trading pairs
            limit: Number of bids/asks to fetch
            
        Returns:
            Dictionary of order book data for each symbol
        """
        try:
            order_books = {}
            for symbol in symbols:
                order_book = self.fetch_order_book(symbol, limit)
                order_books[symbol] = order_book
                
                # Rate limiting
                if symbols.index(symbol) < len(symbols) - 1:
                    asyncio.sleep(0.1)
            
            logger.info(f"Fetched order books for {len(order_books)} symbols")
            return order_books
            
        except Exception as e:
            logger.error(f"Failed to fetch multiple order books: {e}")
            raise
    
    def store_order_book_to_clickhouse(self, symbol: str, order_book_data: Dict) -> bool:
        """
        Store order book data to ClickHouse
        
        ⚠️ 必须严格遵循 ClickHouse 驱动的二维数组写入范式
        """
        try:
            # 1. 严格按照 SQL Schema 的顺序定义列名
            column_names = [
                'ts', 'symbol', 'side', 'price', 'amount', 'exchange', 'ingest_ts'
            ]
            
            # 2. 准备二维数组 (List of Lists)，绝对不能用字典列表 [{...}]!
            rows = []
            timestamp = datetime.now()
            
            # Store bids
            for price, amount in order_book_data['bids']:
                row = [
                    timestamp,                       # ts
                    symbol.replace('/', ''),          # symbol
                    'bid',                           # side
                    float(price),                    # price
                    float(amount),                   # amount
                    self.exchange_name,              # exchange
                    datetime.now()                   # ingest_ts
                ]
                rows.append(row)
            
            # Store asks
            for price, amount in order_book_data['asks']:
                row = [
                    timestamp,                       # ts
                    symbol.replace('/', ''),          # symbol
                    'ask',                           # side
                    float(price),                    # price
                    float(amount),                   # amount
                    self.exchange_name,              # exchange
                    datetime.now()                   # ingest_ts
                ]
                rows.append(row)
            
            # 3. 显式指定 column_names 进行插入
            table_name = 'ods_market_orderbooks'
            self.ch_client.insert(table_name, rows, column_names=column_names)
            
            logger.info(f"Stored {len(rows)} order book records to ClickHouse for {symbol}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to store order book to ClickHouse: {e}")
            return False
    
    def collect_and_store_orderbook(self, symbol: str, limit: int = 20) -> bool:
        """
        Collect and store order book data for a single symbol
        
        Args:
            symbol: Trading pair
            limit: Number of bids/asks to fetch
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Fetch order book data
            order_book_data = self.fetch_order_book(symbol, limit)
            
            if not order_book_data:
                logger.warning(f"No order book data fetched for {symbol}")
                return False
            
            # Store to ClickHouse
            success = self.store_order_book_to_clickhouse(symbol, order_book_data)
            
            if success:
                logger.info(f"Successfully collected and stored order book data for {symbol}")
            
            return success
            
        except Exception as e:
            logger.error(f"Failed to collect and store order book for {symbol}: {e}")
            return False
    
    def collect_and_store_order_books(self, symbols: List[str], limit: int = 20) -> bool:
        """
        Collect and store order book data for multiple symbols
        
        Args:
            symbols: List of trading pairs
            limit: Number of bids/asks to fetch
            
        Returns:
            True if successful, False otherwise
        """
        try:
            success_count = 0
            
            # Fetch order book data
            order_books = self.fetch_multiple_order_books(symbols, limit)
            
            # Store each order book
            for symbol, order_book_data in order_books.items():
                if self.store_order_book_to_clickhouse(symbol, order_book_data):
                    success_count += 1
            
            logger.info(f"Successfully stored {success_count}/{len(symbols)} order book records")
            return success_count == len(symbols)
            
        except Exception as e:
            logger.error(f"Failed to collect and store order books: {e}")
            return False
    
    def calculate_order_book_factors(self, symbol: str, limit: int = 20) -> Dict:
        """
        Calculate order book-based factors
        
        Args:
            symbol: Trading pair
            limit: Number of levels to analyze
            
        Returns:
            Dictionary of calculated factors
        """
        try:
            order_book = self.fetch_order_book(symbol, limit)
            bids = order_book['bids'][:limit]
            asks = order_book['asks'][:limit]
            
            # Calculate depth factors
            bid_depth = sum(float(amount) for _, amount in bids)
            ask_depth = sum(float(amount) for _, amount in asks)
            total_depth = bid_depth + ask_depth
            
            # Calculate spread factors
            best_bid = float(bids[0][0]) if bids else 0
            best_ask = float(asks[0][0]) if asks else 0
            mid_price = (best_bid + best_ask) / 2 if best_bid and best_ask else 0
            spread = best_ask - best_bid
            spread_pct = (spread / best_bid * 100) if best_bid > 0 else 0
            
            # Calculate weighted mid price
            bid_volume = sum(float(amount) for _, amount in bids[:5]) if len(bids) >= 5 else sum(float(amount) for _, amount in bids)
            ask_volume = sum(float(amount) for _, amount in asks[:5]) if len(asks) >= 5 else sum(float(amount) for _, amount in asks)
            
            weighted_bid_price = sum(float(price) * float(amount) for price, amount in bids[:5]) / bid_volume if bid_volume > 0 else best_bid
            weighted_ask_price = sum(float(price) * float(amount) for price, amount in asks[:5]) / ask_volume if ask_volume > 0 else best_ask
            weighted_mid_price = (weighted_bid_price + weighted_ask_price) / 2
            
            # Calculate imbalance factors
            bid_ask_volume_ratio = bid_depth / ask_depth if ask_depth > 0 else float('inf')
            order_flow_imbalance = (bid_depth - ask_depth) / (bid_depth + ask_depth) if total_depth > 0 else 0
            
            # Calculate liquidity factors
            liquidity_depth_10 = sum(float(amount) for _, amount in bids[:10]) + sum(float(amount) for _, amount in asks[:10])
            market_impact_cost = spread / 2  # Simplified market impact estimate
            slippage_estimate = spread_pct / 2  # Simplified slippage estimate
            
            factors = {
                # Depth factors
                'bid_depth_10': bid_depth,
                'ask_depth_10': ask_depth,
                'total_depth': total_depth,
                
                # Spread factors
                'mid_price': mid_price,
                'weighted_mid_price': weighted_mid_price,
                'orderbook_spread': spread,
                'orderbook_spread_pct': spread_pct,
                
                # Imbalance factors
                'bid_ask_volume_ratio': bid_ask_volume_ratio,
                'order_flow_imbalance': order_flow_imbalance,
                
                # Liquidity factors
                'liquidity_depth_10': liquidity_depth_10,
                'market_impact_cost': market_impact_cost,
                'slippage_estimate': slippage_estimate
            }
            
            return factors
            
        except Exception as e:
            logger.error(f"Failed to calculate order book factors for {symbol}: {e}")
            return {}


# Example usage
if __name__ == "__main__":
    # Initialize collector
    collector = OrderBookCollector("binance")
    
    # Collect order book data for multiple symbols
    symbols = ["BTC/USDT", "ETH/USDT", "BNB/USDT"]
    success = collector.collect_and_store_order_books(symbols, limit=20)
    
    if success:
        print("Order book data collection completed successfully")
    else:
        print("Order book data collection failed")
