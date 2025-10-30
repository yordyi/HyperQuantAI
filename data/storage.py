"""
数据存储模块
使用SQLite存储市场数据和交易记录
"""

import logging
import sqlite3
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
from pathlib import Path
import pandas as pd
import json


# ==================== 数据存储类 ====================

class DataStorage:
    """
    数据存储管理器
    使用SQLite存储市场数据、交易记录和策略运行日志
    """

    def __init__(self, db_path: str = 'data/trading.db'):
        """
        初始化数据存储

        Args:
            db_path: 数据库文件路径
        """
        self.db_path = db_path
        self.logger = logging.getLogger(__name__)

        # 确保目录存在
        db_dir = Path(db_path).parent
        db_dir.mkdir(parents=True, exist_ok=True)

        # 初始化数据库
        self._init_database()

        self.logger.info(f"数据存储初始化完成: {db_path}")

    def _init_database(self) -> None:
        """初始化数据库表结构"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # 1. 市场数据表（OHLCV）
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS market_data (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    timeframe TEXT NOT NULL,
                    timestamp INTEGER NOT NULL,
                    datetime TEXT NOT NULL,
                    open REAL NOT NULL,
                    high REAL NOT NULL,
                    low REAL NOT NULL,
                    close REAL NOT NULL,
                    volume REAL NOT NULL,
                    quote_volume REAL,
                    trades INTEGER,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(symbol, timeframe, timestamp)
                )
            ''')

            # 创建索引
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_market_data_symbol_timeframe_timestamp
                ON market_data(symbol, timeframe, timestamp)
            ''')

            # 2. 交易记录表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS trade_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    trade_id TEXT UNIQUE NOT NULL,
                    symbol TEXT NOT NULL,
                    side TEXT NOT NULL,
                    order_type TEXT NOT NULL,
                    size REAL NOT NULL,
                    entry_price REAL NOT NULL,
                    exit_price REAL,
                    leverage INTEGER DEFAULT 1,
                    stop_loss REAL,
                    take_profit REAL,
                    realized_pnl REAL DEFAULT 0,
                    unrealized_pnl REAL DEFAULT 0,
                    pnl_percent REAL DEFAULT 0,
                    fee REAL DEFAULT 0,
                    status TEXT NOT NULL,
                    opened_at TEXT NOT NULL,
                    closed_at TEXT,
                    duration_minutes INTEGER,
                    strategy TEXT,
                    metadata TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # 创建索引
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_trade_records_symbol_opened_at
                ON trade_records(symbol, opened_at)
            ''')

            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_trade_records_status
                ON trade_records(status)
            ''')

            # 3. 订单记录表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS order_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_id TEXT UNIQUE NOT NULL,
                    client_order_id TEXT,
                    symbol TEXT NOT NULL,
                    side TEXT NOT NULL,
                    order_type TEXT NOT NULL,
                    size REAL NOT NULL,
                    price REAL,
                    filled_size REAL DEFAULT 0,
                    average_price REAL DEFAULT 0,
                    fee REAL DEFAULT 0,
                    status TEXT NOT NULL,
                    time_in_force TEXT,
                    reduce_only INTEGER DEFAULT 0,
                    submitted_at TEXT,
                    filled_at TEXT,
                    metadata TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # 4. 策略运行日志表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS strategy_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    strategy_name TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    action TEXT NOT NULL,
                    message TEXT,
                    data TEXT,
                    level TEXT DEFAULT 'INFO',
                    timestamp TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # 创建索引
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_strategy_logs_strategy_timestamp
                ON strategy_logs(strategy_name, timestamp)
            ''')

            # 5. 性能统计表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS performance_stats (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT UNIQUE NOT NULL,
                    total_trades INTEGER DEFAULT 0,
                    winning_trades INTEGER DEFAULT 0,
                    losing_trades INTEGER DEFAULT 0,
                    total_pnl REAL DEFAULT 0,
                    total_fees REAL DEFAULT 0,
                    win_rate REAL DEFAULT 0,
                    avg_win REAL DEFAULT 0,
                    avg_loss REAL DEFAULT 0,
                    profit_factor REAL DEFAULT 0,
                    max_drawdown REAL DEFAULT 0,
                    sharpe_ratio REAL DEFAULT 0,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            conn.commit()
            conn.close()

            self.logger.info("数据库表结构初始化完成")

        except Exception as e:
            self.logger.error(f"初始化数据库失败: {e}", exc_info=True)
            raise

    # ==================== 市场数据 ====================

    def save_market_data(
        self,
        symbol: str,
        data: pd.DataFrame,
        timeframe: str = '1h'
    ) -> int:
        """
        保存市场数据

        Args:
            symbol: 交易对
            data: DataFrame (需要包含 timestamp, open, high, low, close, volume)
            timeframe: 时间周期

        Returns:
            保存的记录数
        """
        try:
            conn = sqlite3.connect(self.db_path)

            # 准备数据
            df = data.copy()
            df['symbol'] = symbol
            df['timeframe'] = timeframe

            # 确保有datetime列
            if 'datetime' not in df.columns:
                if 'timestamp' in df.columns:
                    df['datetime'] = pd.to_datetime(df['timestamp'], unit='ms')
                else:
                    df['datetime'] = df.index

            # 转换为字符串
            df['datetime'] = df['datetime'].astype(str)

            # 选择需要的列
            columns = [
                'symbol', 'timeframe', 'timestamp', 'datetime',
                'open', 'high', 'low', 'close', 'volume'
            ]

            # 添加可选列
            if 'quote_volume' in df.columns:
                columns.append('quote_volume')
            if 'trades' in df.columns:
                columns.append('trades')

            df_to_save = df[columns]

            # 保存到数据库
            df_to_save.to_sql(
                'market_data',
                conn,
                if_exists='append',
                index=False
            )

            conn.close()

            self.logger.info(f"保存市场数据: {symbol} {timeframe} {len(df)}条")
            return len(df)

        except sqlite3.IntegrityError:
            # 数据已存在，尝试更新
            return self._update_market_data(symbol, data, timeframe)
        except Exception as e:
            self.logger.error(f"保存市场数据失败: {e}", exc_info=True)
            return 0

    def _update_market_data(
        self,
        symbol: str,
        data: pd.DataFrame,
        timeframe: str
    ) -> int:
        """更新已存在的市场数据"""
        try:
            updated = 0
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            for _, row in data.iterrows():
                cursor.execute('''
                    UPDATE market_data
                    SET open=?, high=?, low=?, close=?, volume=?
                    WHERE symbol=? AND timeframe=? AND timestamp=?
                ''', (
                    row['open'], row['high'], row['low'],
                    row['close'], row['volume'],
                    symbol, timeframe, row['timestamp']
                ))

                if cursor.rowcount > 0:
                    updated += 1

            conn.commit()
            conn.close()

            self.logger.info(f"更新市场数据: {symbol} {timeframe} {updated}条")
            return updated

        except Exception as e:
            self.logger.error(f"更新市场数据失败: {e}")
            return 0

    def get_historical_data(
        self,
        symbol: str,
        timeframe: str = '1h',
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
        limit: Optional[int] = None
    ) -> pd.DataFrame:
        """
        获取历史数据

        Args:
            symbol: 交易对
            timeframe: 时间周期
            start: 开始时间
            end: 结束时间
            limit: 数量限制

        Returns:
            DataFrame
        """
        try:
            conn = sqlite3.connect(self.db_path)

            # 构建查询
            query = '''
                SELECT timestamp, datetime, open, high, low, close, volume,
                       quote_volume, trades
                FROM market_data
                WHERE symbol=? AND timeframe=?
            '''
            params = [symbol, timeframe]

            # 添加时间过滤
            if start:
                start_ts = int(start.timestamp() * 1000)
                query += ' AND timestamp >= ?'
                params.append(start_ts)

            if end:
                end_ts = int(end.timestamp() * 1000)
                query += ' AND timestamp <= ?'
                params.append(end_ts)

            # 排序和限制
            query += ' ORDER BY timestamp DESC'

            if limit:
                query += f' LIMIT {limit}'

            # 执行查询
            df = pd.read_sql_query(query, conn, params=params)

            # 转换datetime
            if not df.empty:
                df['datetime'] = pd.to_datetime(df['datetime'])
                df.set_index('datetime', inplace=True)
                df.sort_index(inplace=True)

            conn.close()

            self.logger.info(f"获取历史数据: {symbol} {timeframe} {len(df)}条")
            return df

        except Exception as e:
            self.logger.error(f"获取历史数据失败: {e}", exc_info=True)
            return pd.DataFrame()

    # ==================== 交易记录 ====================

    def save_trade_record(self, trade: Dict[str, Any]) -> bool:
        """
        保存交易记录

        Args:
            trade: 交易记录字典
                {
                    'trade_id': str,
                    'symbol': str,
                    'side': str,
                    'order_type': str,
                    'size': float,
                    'entry_price': float,
                    'exit_price': float (optional),
                    'leverage': int,
                    'stop_loss': float,
                    'take_profit': float,
                    'realized_pnl': float,
                    'fee': float,
                    'status': str,
                    'opened_at': str/datetime,
                    'closed_at': str/datetime (optional),
                    'strategy': str,
                    'metadata': dict
                }

        Returns:
            是否成功
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # 准备数据
            trade_data = trade.copy()

            # 转换时间
            if isinstance(trade_data.get('opened_at'), datetime):
                trade_data['opened_at'] = trade_data['opened_at'].isoformat()
            if isinstance(trade_data.get('closed_at'), datetime):
                trade_data['closed_at'] = trade_data['closed_at'].isoformat()

            # 计算持续时间
            if trade_data.get('closed_at'):
                opened_at = datetime.fromisoformat(trade_data['opened_at'])
                closed_at = datetime.fromisoformat(trade_data['closed_at'])
                duration = (closed_at - opened_at).total_seconds() / 60
                trade_data['duration_minutes'] = int(duration)

            # 序列化metadata
            if 'metadata' in trade_data and trade_data['metadata']:
                trade_data['metadata'] = json.dumps(trade_data['metadata'])

            # 插入记录
            cursor.execute('''
                INSERT OR REPLACE INTO trade_records (
                    trade_id, symbol, side, order_type, size,
                    entry_price, exit_price, leverage,
                    stop_loss, take_profit, realized_pnl, unrealized_pnl,
                    pnl_percent, fee, status, opened_at, closed_at,
                    duration_minutes, strategy, metadata
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                trade_data.get('trade_id'),
                trade_data.get('symbol'),
                trade_data.get('side'),
                trade_data.get('order_type', 'MARKET'),
                trade_data.get('size'),
                trade_data.get('entry_price'),
                trade_data.get('exit_price'),
                trade_data.get('leverage', 1),
                trade_data.get('stop_loss'),
                trade_data.get('take_profit'),
                trade_data.get('realized_pnl', 0),
                trade_data.get('unrealized_pnl', 0),
                trade_data.get('pnl_percent', 0),
                trade_data.get('fee', 0),
                trade_data.get('status'),
                trade_data.get('opened_at'),
                trade_data.get('closed_at'),
                trade_data.get('duration_minutes'),
                trade_data.get('strategy'),
                trade_data.get('metadata')
            ))

            conn.commit()
            conn.close()

            self.logger.info(f"保存交易记录: {trade_data.get('trade_id')}")
            return True

        except Exception as e:
            self.logger.error(f"保存交易记录失败: {e}", exc_info=True)
            return False

    def get_trade_records(
        self,
        symbol: Optional[str] = None,
        status: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: Optional[int] = None
    ) -> pd.DataFrame:
        """
        获取交易记录

        Args:
            symbol: 交易对过滤
            status: 状态过滤 ('open', 'closed')
            start_date: 开始日期
            end_date: 结束日期
            limit: 数量限制

        Returns:
            DataFrame
        """
        try:
            conn = sqlite3.connect(self.db_path)

            # 构建查询
            query = 'SELECT * FROM trade_records WHERE 1=1'
            params = []

            if symbol:
                query += ' AND symbol=?'
                params.append(symbol)

            if status:
                query += ' AND status=?'
                params.append(status)

            if start_date:
                query += ' AND opened_at >= ?'
                params.append(start_date.isoformat())

            if end_date:
                query += ' AND opened_at <= ?'
                params.append(end_date.isoformat())

            query += ' ORDER BY opened_at DESC'

            if limit:
                query += f' LIMIT {limit}'

            # 执行查询
            df = pd.read_sql_query(query, conn, params=params)

            # 解析metadata
            if not df.empty and 'metadata' in df.columns:
                df['metadata'] = df['metadata'].apply(
                    lambda x: json.loads(x) if x else {}
                )

            conn.close()

            self.logger.info(f"获取交易记录: {len(df)}条")
            return df

        except Exception as e:
            self.logger.error(f"获取交易记录失败: {e}", exc_info=True)
            return pd.DataFrame()

    # ==================== 订单记录 ====================

    def save_order_record(self, order: Dict[str, Any]) -> bool:
        """保存订单记录"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # 准备数据
            order_data = order.copy()

            # 转换时间
            if isinstance(order_data.get('submitted_at'), datetime):
                order_data['submitted_at'] = order_data['submitted_at'].isoformat()
            if isinstance(order_data.get('filled_at'), datetime):
                order_data['filled_at'] = order_data['filled_at'].isoformat()

            # 序列化metadata
            if 'metadata' in order_data and order_data['metadata']:
                order_data['metadata'] = json.dumps(order_data['metadata'])

            # 插入记录
            cursor.execute('''
                INSERT OR REPLACE INTO order_records (
                    order_id, client_order_id, symbol, side, order_type,
                    size, price, filled_size, average_price, fee,
                    status, time_in_force, reduce_only, submitted_at,
                    filled_at, metadata
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                order_data.get('order_id'),
                order_data.get('client_order_id'),
                order_data.get('symbol'),
                order_data.get('side'),
                order_data.get('order_type'),
                order_data.get('size'),
                order_data.get('price'),
                order_data.get('filled_size', 0),
                order_data.get('average_price', 0),
                order_data.get('fee', 0),
                order_data.get('status'),
                order_data.get('time_in_force'),
                1 if order_data.get('reduce_only') else 0,
                order_data.get('submitted_at'),
                order_data.get('filled_at'),
                order_data.get('metadata')
            ))

            conn.commit()
            conn.close()

            return True

        except Exception as e:
            self.logger.error(f"保存订单记录失败: {e}", exc_info=True)
            return False

    # ==================== 策略日志 ====================

    def save_strategy_log(
        self,
        strategy_name: str,
        symbol: str,
        action: str,
        message: str = '',
        data: Optional[Dict] = None,
        level: str = 'INFO'
    ) -> bool:
        """保存策略运行日志"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            timestamp = datetime.utcnow().isoformat()
            data_json = json.dumps(data) if data else None

            cursor.execute('''
                INSERT INTO strategy_logs (
                    strategy_name, symbol, action, message, data, level, timestamp
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (strategy_name, symbol, action, message, data_json, level, timestamp))

            conn.commit()
            conn.close()

            return True

        except Exception as e:
            self.logger.error(f"保存策略日志失败: {e}")
            return False

    # ==================== 统计分析 ====================

    def get_trading_statistics(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        获取交易统计信息

        Args:
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            统计字典
        """
        try:
            # 获取交易记录
            trades = self.get_trade_records(
                status='closed',
                start_date=start_date,
                end_date=end_date
            )

            if trades.empty:
                return {
                    'total_trades': 0,
                    'winning_trades': 0,
                    'losing_trades': 0,
                    'win_rate': 0.0,
                    'total_pnl': 0.0,
                    'total_fees': 0.0,
                    'avg_win': 0.0,
                    'avg_loss': 0.0,
                    'profit_factor': 0.0
                }

            # 计算统计
            winning_trades = trades[trades['realized_pnl'] > 0]
            losing_trades = trades[trades['realized_pnl'] <= 0]

            total_wins = len(winning_trades)
            total_losses = len(losing_trades)
            total_trades = len(trades)

            total_pnl = trades['realized_pnl'].sum()
            total_fees = trades['fee'].sum()

            avg_win = winning_trades['realized_pnl'].mean() if total_wins > 0 else 0
            avg_loss = losing_trades['realized_pnl'].mean() if total_losses > 0 else 0

            total_gains = winning_trades['realized_pnl'].sum() if total_wins > 0 else 0
            total_losses_amt = abs(losing_trades['realized_pnl'].sum()) if total_losses > 0 else 0
            profit_factor = total_gains / total_losses_amt if total_losses_amt > 0 else 0

            return {
                'total_trades': total_trades,
                'winning_trades': total_wins,
                'losing_trades': total_losses,
                'win_rate': (total_wins / total_trades * 100) if total_trades > 0 else 0,
                'total_pnl': total_pnl,
                'total_fees': total_fees,
                'net_pnl': total_pnl - total_fees,
                'avg_win': avg_win,
                'avg_loss': avg_loss,
                'profit_factor': profit_factor,
                'total_gains': total_gains,
                'total_losses': total_losses_amt
            }

        except Exception as e:
            self.logger.error(f"获取交易统计失败: {e}", exc_info=True)
            return {}

    def clean_old_data(
        self,
        table: str = 'market_data',
        days: int = 90
    ) -> int:
        """
        清理旧数据

        Args:
            table: 表名
            days: 保留天数

        Returns:
            删除的记录数
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cutoff_date = datetime.utcnow() - timedelta(days=days)
            cutoff_ts = int(cutoff_date.timestamp() * 1000)

            if table == 'market_data':
                cursor.execute(
                    'DELETE FROM market_data WHERE timestamp < ?',
                    (cutoff_ts,)
                )
            elif table == 'strategy_logs':
                cutoff_iso = cutoff_date.isoformat()
                cursor.execute(
                    'DELETE FROM strategy_logs WHERE timestamp < ?',
                    (cutoff_iso,)
                )

            deleted = cursor.rowcount
            conn.commit()
            conn.close()

            self.logger.info(f"清理旧数据: {table} 删除{deleted}条")
            return deleted

        except Exception as e:
            self.logger.error(f"清理旧数据失败: {e}")
            return 0
