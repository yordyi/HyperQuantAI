"""
交易所工厂模式
支持多个交易所的统一接口
"""

import logging
from typing import Dict, Any, Union

from core.exchange import HyperliquidClient
from core.binance_exchange import BinanceExchange


class ExchangeFactory:
    """
    交易所工厂类
    根据配置创建对应的交易所实例
    """

    @staticmethod
    def create_exchange(config: Dict[str, Any]) -> Union[HyperliquidClient, BinanceExchange]:
        """
        创建交易所实例

        Args:
            config: 配置字典，包含交易所类型和认证信息

        Returns:
            交易所实例

        Raises:
            ValueError: 不支持的交易所类型
        """
        logger = logging.getLogger(__name__)

        exchange_name = config.get('name', '').lower()
        testnet = config.get('testnet', False)

        logger.info(f"🏭 创建交易所实例: {exchange_name} ({'测试网' if testnet else '主网'})")

        # Hyperliquid
        if exchange_name == 'hyperliquid':
            private_key = config.get('private_key')
            if not private_key:
                raise ValueError("Hyperliquid 需要提供 private_key")

            return HyperliquidClient(
                private_key=private_key,
                testnet=testnet
            )

        # Binance
        elif exchange_name == 'binance':
            api_key = config.get('api_key')
            api_secret = config.get('api_secret')

            if not api_key or not api_secret:
                raise ValueError("Binance 需要提供 api_key 和 api_secret")

            # 判断是现货还是合约
            market_type = config.get('market_type', 'spot').lower()
            is_futures = market_type == 'futures'

            logger.info(f"   市场类型: {'合约' if is_futures else '现货'}")

            return BinanceExchange(
                api_key=api_key,
                api_secret=api_secret,
                testnet=testnet,
                is_futures=is_futures
            )

        # 其他交易所可以在这里扩展
        # elif exchange_name == 'okx':
        #     return OKXExchange(...)
        # elif exchange_name == 'bybit':
        #     return BybitExchange(...)

        else:
            raise ValueError(
                f"不支持的交易所: {exchange_name}. "
                f"支持的交易所: hyperliquid, binance"
            )


def get_exchange_info(exchange_name: str) -> Dict[str, Any]:
    """
    获取交易所信息

    Args:
        exchange_name: 交易所名称

    Returns:
        Dict: 交易所信息
    """
    exchange_info = {
        'hyperliquid': {
            'name': 'Hyperliquid',
            'type': 'DEX',
            'auth_method': 'private_key',
            'supports_testnet': True,
            'markets': ['perpetual'],
            'fees': {
                'maker': 0.0002,
                'taker': 0.0005
            }
        },
        'binance': {
            'name': 'Binance',
            'type': 'CEX',
            'auth_method': 'api_key_secret',
            'supports_testnet': True,
            'markets': ['spot', 'futures'],
            'fees': {
                'spot': {
                    'maker': 0.001,
                    'taker': 0.001
                },
                'futures': {
                    'maker': 0.0002,
                    'taker': 0.0004
                }
            }
        }
    }

    return exchange_info.get(exchange_name.lower(), {})


# ==================== 示例使用 ====================

if __name__ == "__main__":
    # 配置日志
    logging.basicConfig(level=logging.INFO)

    # 示例1: 创建 Hyperliquid 实例
    hyperliquid_config = {
        'name': 'hyperliquid',
        'private_key': '0x...',
        'testnet': True
    }

    # hyperliquid_exchange = ExchangeFactory.create_exchange(hyperliquid_config)

    # 示例2: 创建 Binance 现货实例
    binance_spot_config = {
        'name': 'binance',
        'api_key': 'your_api_key',
        'api_secret': 'your_api_secret',
        'testnet': True,
        'market_type': 'spot'
    }

    # binance_spot = ExchangeFactory.create_exchange(binance_spot_config)

    # 示例3: 创建 Binance 合约实例
    binance_futures_config = {
        'name': 'binance',
        'api_key': 'your_api_key',
        'api_secret': 'your_api_secret',
        'testnet': True,
        'market_type': 'futures'
    }

    # binance_futures = ExchangeFactory.create_exchange(binance_futures_config)

    # 获取交易所信息
    binance_info = get_exchange_info('binance')
    print(f"Binance 信息: {binance_info}")
