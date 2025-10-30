"""
Hyperliquid 签名工具
实现 EIP-712 标准签名
"""

import json
import msgpack
from typing import Dict, Any
from eth_account import Account
from eth_account.messages import encode_typed_data
from eth_utils import keccak


# ==================== 常量定义 ====================

MAINNET_CHAIN_ID = "0x66eee"
TESTNET_CHAIN_ID = "0x66eee"

MAINNET_NAME = "Mainnet"
TESTNET_NAME = "Testnet"


# ==================== 数值转换 ====================

def float_to_wire(x: float) -> str:
    """
    将浮点数转换为链上格式（8位小数精度）

    Args:
        x: 浮点数

    Returns:
        字符串格式的数值
    """
    rounded = "{:.8f}".format(x)
    # 移除尾部的0
    if "." in rounded:
        rounded = rounded.rstrip("0").rstrip(".")
    return rounded


def float_to_usd_int(x: float) -> int:
    """
    将浮点数转换为 USD 整数（6位精度）

    Args:
        x: 浮点数

    Returns:
        整数值
    """
    return int(round(x * 1e6))


def float_to_int_for_hashing(x: float) -> int:
    """
    将浮点数转换为用于哈希的整数（8位精度）

    Args:
        x: 浮点数

    Returns:
        整数值
    """
    return int(round(x * 1e8))


# ==================== 哈希计算 ====================

def action_hash(action: Dict, vault_address: str, nonce: int) -> bytes:
    """
    计算操作的哈希值

    Args:
        action: 操作数据
        vault_address: 金库地址
        nonce: 随机数

    Returns:
        哈希值（bytes）
    """
    # 使用 msgpack 序列化
    data = msgpack.packb(action)

    # 添加 vault address 和 nonce
    if vault_address:
        data += bytes.fromhex(vault_address[2:])  # 移除 0x 前缀
    data += nonce.to_bytes(8, "big")

    # Keccak-256 哈希
    return keccak(data)


# ==================== EIP-712 签名 ====================

def construct_phantom_agent(hash_value: bytes, is_mainnet: bool) -> Dict:
    """
    构建幻影代理结构

    Args:
        hash_value: 操作哈希
        is_mainnet: 是否主网

    Returns:
        代理结构
    """
    return {
        "source": "a" if is_mainnet else "b",
        "connectionId": hash_value.hex()
    }


def get_domain(is_mainnet: bool) -> Dict:
    """
    获取 EIP-712 域

    Args:
        is_mainnet: 是否主网

    Returns:
        域结构
    """
    return {
        "name": "Exchange",
        "version": "1",
        "chainId": 1337,
        "verifyingContract": "0x0000000000000000000000000000000000000000"
    }


def sign_typed_data(wallet: Account, typed_data: Dict) -> Dict:
    """
    签名类型化数据（EIP-712）

    Args:
        wallet: 钱包账户
        typed_data: 类型化数据

    Returns:
        签名结果 {r, s, v}
    """
    # 编码类型化数据
    encoded_data = encode_typed_data(full_message=typed_data)

    # 签名
    signed_message = wallet.sign_message(encoded_data)

    # 提取签名组件
    return {
        "r": "0x" + signed_message.r.to_bytes(32, "big").hex(),
        "s": "0x" + signed_message.s.to_bytes(32, "big").hex(),
        "v": signed_message.v
    }


# ==================== 订单签名 ====================

def sign_order_action(
    wallet: Account,
    action: Dict,
    vault_address: str,
    nonce: int,
    is_mainnet: bool
) -> Dict:
    """
    签名订单操作

    Args:
        wallet: 钱包账户
        action: 操作数据
        vault_address: 金库地址（可选）
        nonce: 随机数
        is_mainnet: 是否主网

    Returns:
        签名后的操作
    """
    # 计算操作哈希
    hash_value = action_hash(action, vault_address or "", nonce)

    # 构建幻影代理
    phantom_agent = construct_phantom_agent(hash_value, is_mainnet)

    # 构建 EIP-712 消息
    typed_data = {
        "domain": get_domain(is_mainnet),
        "primaryType": "Agent",
        "types": {
            "EIP712Domain": [
                {"name": "name", "type": "string"},
                {"name": "version", "type": "string"},
                {"name": "chainId", "type": "uint256"},
                {"name": "verifyingContract", "type": "address"}
            ],
            "Agent": [
                {"name": "source", "type": "string"},
                {"name": "connectionId", "type": "bytes32"}
            ]
        },
        "message": phantom_agent
    }

    # 签名
    signature = sign_typed_data(wallet, typed_data)

    # 返回签名后的操作
    return {
        "action": action,
        "nonce": nonce,
        "signature": signature,
        "vaultAddress": vault_address
    }


def sign_user_signed_action(
    wallet: Account,
    action: Dict,
    payload_types: Dict,
    primary_type: str,
    is_mainnet: bool
) -> Dict:
    """
    签名用户自定义操作

    Args:
        wallet: 钱包账户
        action: 操作数据
        payload_types: 负载类型定义
        primary_type: 主类型
        is_mainnet: 是否主网

    Returns:
        签名结果
    """
    # 添加链信息
    action_copy = action.copy()
    action_copy["signatureChainId"] = MAINNET_CHAIN_ID if is_mainnet else TESTNET_CHAIN_ID
    action_copy["hyperliquidChain"] = MAINNET_NAME if is_mainnet else TESTNET_NAME

    # 构建 EIP-712 消息
    typed_data = {
        "domain": {
            "name": "HyperliquidSignTransaction",
            "version": "1",
            "chainId": 421614 if is_mainnet else 421613,
            "verifyingContract": "0x0000000000000000000000000000000000000000"
        },
        "primaryType": primary_type,
        "types": {
            "EIP712Domain": [
                {"name": "name", "type": "string"},
                {"name": "version", "type": "string"},
                {"name": "chainId", "type": "uint256"},
                {"name": "verifyingContract", "type": "address"}
            ],
            **payload_types
        },
        "message": action_copy
    }

    # 签名
    return sign_typed_data(wallet, typed_data)


# ==================== 订单构建辅助 ====================

def order_request_to_dict(
    coin: str,
    is_buy: bool,
    size: float,
    limit_px: float,
    reduce_only: bool,
    order_type: Dict,
    cloid: str = None
) -> Dict:
    """
    构建订单请求字典

    Args:
        coin: 交易对
        is_buy: 是否买入
        size: 数量
        limit_px: 限价
        reduce_only: 是否只减仓
        order_type: 订单类型
        cloid: 客户端订单ID

    Returns:
        订单字典
    """
    order = {
        "a": coin,  # asset
        "b": is_buy,  # is_buy
        "p": float_to_wire(limit_px),  # price
        "s": float_to_wire(size),  # size
        "r": reduce_only,  # reduce_only
        "t": order_type
    }

    if cloid:
        order["c"] = cloid

    return order


def order_type_to_wire(
    limit_tif: str = "Gtc",
    trigger_px: float = None,
    is_market: bool = False,
    trigger_signal: str = None
) -> Dict:
    """
    构建订单类型

    Args:
        limit_tif: 限价单有效期
        trigger_px: 触发价格
        is_market: 是否市价单
        trigger_signal: 触发信号

    Returns:
        订单类型字典
    """
    if is_market:
        return {"market": {}}

    if trigger_px:
        trigger_data = {
            "triggerPx": float_to_wire(trigger_px),
            "isMarket": is_market,
            "tpsl": trigger_signal or "tp"
        }
        return {"trigger": trigger_data}

    return {"limit": {"tif": limit_tif}}


# ==================== 取消订单签名 ====================

def cancel_request_to_dict(coin: str, oid: int) -> Dict:
    """
    构建取消订单请求

    Args:
        coin: 交易对
        oid: 订单ID

    Returns:
        取消请求字典
    """
    return {
        "a": coin,
        "o": oid
    }


# ==================== 修改杠杆签名 ====================

def leverage_request_to_dict(coin: str, is_cross: bool, leverage: int) -> Dict:
    """
    构建杠杆修改请求

    Args:
        coin: 交易对
        is_cross: 是否全仓
        leverage: 杠杆倍数

    Returns:
        杠杆请求字典
    """
    return {
        "type": "updateLeverage",
        "asset": coin,
        "isCross": is_cross,
        "leverage": leverage
    }
