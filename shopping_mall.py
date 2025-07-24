from log import logger
from typing import Any
import requests
from urllib.parse import urljoin
import json

class ShoppingMall:
   
    base_url: str = "http://api.shop.sr007.com"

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
        if resp.ok:
            raw_content = resp.content.decode("utf-8")
            data = json.loads(raw_content)
            logger.info(f"Response data of {name}: {data}")
            code = data["code"]
            res = {}
            if code == 0:
                res["status"] = "success"
                res["data"] = data["data"]
            elif code == 1:
                res["status"] = "failed"
                res["msg"] = data["msg"]
            return res
        else:
            raise RuntimeError(f"Failed to request url: {request_url} with status code: {resp.status_code}")

    @classmethod
    def register(cls, username: str, password: str) -> dict[str, Any]:
        return cls._handle_request(name="register", method="post", url_path="/app/index/user/register", 
            payload={"username": username, "password": password, "repassword": password})

    @classmethod
    def login(cls, username: str, password: str) -> dict[str, Any]:
        return cls._handle_request(name="login", method="post", url_path="/app/index/user/login", 
            payload={"username": username, "password": password}, 
            content_type="application/x-www-form-urlencoded")

    @classmethod
    def session_aware(cls, username: str, password: str = "123456"):
        try:
            register_res = cls.register(username=username, password=password)
            if register_res["status"] == "success":
                logger.info(f"=== Registered new username: {username}")
            res = cls.login(username=username, password=password)
            if res["status"] == "success":
                user_id = res["data"]["id"]
                token = res["data"]["token"]
                logger.info(f"=== Got user_id: {user_id}, username: {username}, token: {token} for session aware.")
                return cls(user_id, token)
            else:
                logger.error(f"=== Failed to request session aware user: {username} with response: {res["msg"]}")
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
    
if __name__ == "__main__":
    # resp = ShoppingMall.register(username="wknet123@zen6.com", password="1234")
    # logger.info(f"Response: {resp}")
    # resp = ShoppingMall.login(username="wknet123@zen6.com", password="1234")
    # logger.info(f"Response: {resp}")    
    # resp = ShoppingMall.session_aware(username="wknet123@zen6.com", password="1234").create_user_address(address_name="my_address2", address="Shanghai", mobile="1335556666")
    # logger.info(f"Response: {resp}")
    # resp = ShoppingMall.session_aware(username="wknet123@zen6.com", password="1234").list_user_address()
    # logger.info(f"Response: {resp}")
    resp = ShoppingMall.session_aware(username="wknet123@zen11.com", password="1234").create_order(address_name="my_address1", address="Sjz", mobile="1335556666", product_id=82, quantity=1)
    logger.info(f"Response: {resp}")