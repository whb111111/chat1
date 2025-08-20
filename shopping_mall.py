from log import logger
from typing import Any
import requests
from urllib.parse import urljoin
import json

from dotenv import load_dotenv
import os
import redis

load_dotenv()

REDIS_HOST = os.environ.get("REDIS_HOST", "120.133.37.233")
REDIS_PORT = os.environ.get("REDIS_PORT", 6379)
REDIS_DB = os.environ.get("REDIS_DB", 0)
MALL_API_BASE_URL = os.environ.get("MALL_API_BASE_URL")

redis_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB, decode_responses=True)

class ShoppingMall:
   
    base_url: str = MALL_API_BASE_URL
    prefix: str = "mall_"

    @classmethod
    def mart_item_adapter(cls, id: str) -> dict[str, Any]:
        base_url = cls.base_url
        request_url = f"{base_url}/app/index/thing/detail?id={id}"
        res = requests.get(request_url)
        logger.info(f"requested url: {request_url} with status: {res.status_code}")
        if res.ok:
            content = res.content.decode("utf-8")
            data = json.loads(content)
            item_info = {"id": id}
            payload = data["data"]
            item_info["brand"] = payload["brand"]
            item_info["name"] = payload["title"]
            item_info["description"] = payload["description"]
            item_info["type"] = payload["brand"]
            item_info["price"] = payload["price"]
            item_info["shop"] = "Mall"
            item_info["thumbnail"] = os.path.basename(payload["cover"])
            item_info["image_url"] = urljoin(base_url, payload["cover"])
            item_attr_list = payload["product_attributes"]
            specs = {}
            for item_attr in item_attr_list:
                key = item_attr["code"]
                val = item_attr["value"]
                specs[key] = val
            item_info["specs"] = specs
            logger.info(f"item_info in mart_adapter: {item_info}")
            return item_info
        else:
            raise RuntimeError(f"Failed to request api: {request_url} with status code: {res.status_code}")


    @classmethod
    def _handle_request(cls, name: str, method: str, url_path: str, payload: dict[str, Any] = None, token: str = None, content_type: str = "application/json") -> dict[str, Any] | RuntimeError:
        request_url = urljoin(cls.base_url, url_path)
        headers = {"Content-Type": content_type}
        if token:
            headers["Token"] = token
        logger.info(f"Request name: {name}, method: {method}, url: {request_url}, payload: {payload}, headers: {headers}")
        resp = None
        if method == "get":
            resp = requests.get(url=request_url, headers=headers)
        if method == "post":
            if content_type == "application/x-www-form-urlencoded":
                resp = requests.post(url=request_url, data=payload, headers=headers)
            elif content_type == "application/json":
                resp = requests.post(url=request_url, json=payload, headers=headers)
        res = {}
        if resp.ok:
            raw_content = resp.content.decode("utf-8")
            data = json.loads(raw_content)
            logger.info(f"Response data of {name}: {data}")
            code = data["code"]
            if code == 0:
                res["status"] = "success"
                res["data"] = data["data"]
            elif code == 1:
                res["status"] = "failed"
                res["msg"] = data["msg"]
        else:
            msg = f"Requested url: {request_url} with status code: {resp.status_code}"
            logger.info(msg)
            res["status"] = "failed"
            res["msg"] = msg
        return res

    @classmethod
    def register(cls, wallet_address: str, username: str, password: str) -> dict[str, Any]:
        return cls._handle_request(name="register", method="post", url_path="/app/index/user/register", 
            payload={"wallet_address": wallet_address, "username": username, "password": password, "repassword": password})

    @classmethod
    def login(cls, username: str, password: str) -> dict[str, Any]:
        return cls._handle_request(name="login", method="post", url_path="/app/index/user/login", 
            payload={"username": username, "password": password}, 
            content_type="application/x-www-form-urlencoded")

    @classmethod
    def user_exists(cls, wallet_address: str) -> dict[str, Any]:
        return cls._handle_request(name="user_exists", method="get", url_path=f"/app/index/user/info?wallet_address={wallet_address}")

    @classmethod
    def session_from_wallet(cls, wallet_address: str):
        """Attempt to create a session only via wallet address lookup.

        If backend returns user info containing at least id, username, token, reuse it directly
        and cache in redis. Returns ShoppingMall instance or None.
        """
        try:
            res = cls.user_exists(wallet_address)
            if res.get("status") == "success":
                data = res.get("data") or {}
                user_id = data.get("id") or data.get("user_id")
                username = data.get("username")
                token = data.get("token")
                if user_id and username and token:
                    payload = {"user_id": user_id, "username": username, "token": token}
                    key = f"{cls.prefix}{wallet_address}"
                    redis_client.set(key, json.dumps(payload))
                    logger.info(f"=== session_from_wallet reused user: {username} (id={user_id})")
                    return cls(user_id, token)
                else:
                    logger.info("=== session_from_wallet missing fields (need id, username, token)")
            else:
                logger.info("=== session_from_wallet user not found by wallet")
        except Exception as e:
            logger.error(f"=== session_from_wallet error: {e}")
        return None
    
    @classmethod
    def get_account_session(cls, wallet_address: str) -> dict[str, Any]:
        key = f"{cls.prefix}{wallet_address}"
        stored_account = redis_client.get(key)
        if stored_account:
            payload = json.loads(stored_account)
            logger.info(f"=== Got account from stored_account: {payload}")
            return payload
        return None

    @classmethod
    def session_aware(cls, wallet_address: str, username: str = None, password: str = None):
        try:
            account_session = cls.get_account_session(wallet_address)
            if account_session:
                user_id = account_session["user_id"]
                token = account_session["token"]
                return cls(user_id, token)
            else:
                # First try to derive session only via wallet lookup
                session = cls.session_from_wallet(wallet_address)
                if session:
                    return session
                # Fallback: need provided username/password to register/login
                register_res = cls.register(wallet_address=wallet_address, username=username, password=password)
                if register_res["status"] == "success":
                    logger.info(f"=== Registered new username: {username}")
                res = cls.login(username=username, password=password)
                if res["status"] == "success":
                    user_id = res["data"]["id"]
                    username = res["data"]["username"]
                    token = res["data"]["token"]
                    payload = {"user_id": user_id, "username": username, "token": token}
                    key = f"{cls.prefix}{wallet_address}"
                    redis_client.set(key, json.dumps(payload))
                    logger.info(f"=== Got user_id: {user_id}, username: {username}, token: {token} for session aware.")
                    return cls(user_id, token)
                else:
                    logger.error(f"=== Failed to request session aware user: {username} with response: {res.get('msg')}")
                    return None
        except RuntimeError as e:
            logger.error(f"=== Failed to get session info with username: {username} as {e}")
            None

    def __init__(self, user_id: int, token: str):
        self.user_id = user_id
        self.token = token
        
    def create_user_address(self, address_name: str, address: str, mobile: str) -> dict[str, Any]:
        payload = {
            "user": self.user_id,
            "name": address_name,
            "desc": address,
            "mobile": mobile,
            "default": True
        }
        return ShoppingMall._handle_request(name="create_user_address", method="post", url_path="/app/index/address/create",
            payload=payload, content_type="application/x-www-form-urlencoded", token=self.token)
    
    def list_user_address(self) -> list[dict[str, Any]]:
        return ShoppingMall._handle_request(name="list_user_address", method="get", url_path=f"app/index/address/list?userId={self.user_id}",
            token=self.token)
    
    def create_order(self, address_name: str, address: str, mobile: str, product_id: int, quantity: int) -> dict[str, Any]:
        resp_address = self.list_user_address()
        default_address = None
        for address in resp_address["data"]:
            if address["name"] == address_name:
                default_address = address
                break
        if not default_address:
            resp_address = self.create_user_address(address_name, address, mobile)
            default_address = resp_address["data"]
        payload = {
            "user": self.user_id,
            "thing": product_id,
            "count": quantity,
            "receiver_name": default_address["name"],
            "receiver_phone": default_address["mobile"],
            "receiver_address": default_address["desc"]
        }
        return ShoppingMall._handle_request(name="create_order", method="post", url_path="/app/index/order/create", 
            payload=payload, content_type="application/x-www-form-urlencoded", token=self.token)
    
    def update_order(self, order_id: str) -> dict[str, Any]:
        return ShoppingMall._handle_request(name="update_order", method="post", payload={},
                                             url_path=f"/app/admin/order/pay_success?orderid={order_id}", token=self.token)
    
    def list_order(self) -> dict[str, Any]:
        return ShoppingMall._handle_request(name="list_order", method="post", url_path="app/index/order/user_order_list", token=self.token)
    
    
if __name__ == "__main__":
    # resp = ShoppingMall.register(wallet_address="0x1234567890", username="wknet123@zen8.com", password="1234")
    # logger.info(f"Response: {resp}")
    # resp = ShoppingMall.login(username="wang@zen1.com", password="1234")
    # logger.info(f"Response: {resp}")    
    # resp = ShoppingMall.session_aware(username="wknet123@zen6.com", password="1234").create_user_address(address_name="my_address2", address="Shanghai", mobile="1335556666")
    # logger.info(f"Response: {resp}")
    # resp = ShoppingMall.session_aware(wallet_address="0x1234567890", username="wknet123@zen6.com", password="1234").list_user_address()
    # logger.info(f"Response: {resp}")
    # resp = ShoppingMall.session_aware(username="wknet123@zen11.com", password="1234").create_order(address_name="my_address1", address="Sjz", mobile="1335556666", product_id=82, quantity=1)
    # logger.info(f"Response: {resp}")
    # resp = ShoppingMall.get_account_session("0x840708dafdf68f8a66ea822b93b8b7dadc3010f5")
    # logger.info(f"Response: {resp}")

    # payload = {"user_id": 17, "username": "wang@zen1.com", "token": "ff594c46d90ee2d988270e40f9ccea61"}
    # redis_client.set("mall_0x840708dafdf68f8a66ea822b93b8b7dadc3010f5_1", json.dumps(payload))
    resp = redis_client.get("mall_0x840708dafdf68f8a66ea822b93b8b7dadc3010f5_18")
    logger.info(f"Resp: {resp}")