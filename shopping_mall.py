from log import logger
from typing import Any
import requests
from urllib.parse import urljoin
import json

from dotenv import load_dotenv
import os

load_dotenv()

MALL_API_BASE_URL = os.environ.get("MALL_API_BASE_URL")

class ShoppingMall:
   
    base_url: str = MALL_API_BASE_URL
    prefix: str = "mall_"

    @classmethod
    def _handle_request(cls, name: str, method: str, url_path: str, payload: dict[str, Any] = None, token: str = None, content_type: str = "application/json") -> dict[str, Any] | RuntimeError:
        request_url = urljoin(cls.base_url, url_path)
        headers = {"Content-Type": content_type}
        if token:
            headers["Token"] = token
            headers["Authorization"] = token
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
            if code == "00000":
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
        return cls._handle_request(name="register", method="post", url_path="/mall4cloud_user/ua/user/chatregister", 
            payload={"walletAddress": wallet_address, "nickName": username,"userName": username, "password": password, "repassword": password})

    @classmethod
    def login(cls, username: str, password: str) -> dict[str, Any]:
        return cls._handle_request(name="login", method="post", url_path="/mall4cloud_auth//ua/login_chat", 
            payload={"principal": username, "credentials": password, "sysType": 0}, 
            content_type="application/json")

    @classmethod
    def user_exists(cls, wallet_address: str) -> dict[str, Any]:
        return cls._handle_request(name="user_exists", method="post", url_path=f"/mall4cloud_user/ua/user/get_info_wallet_address",payload={"walletAddress":wallet_address},content_type = "application/json")
    
    @classmethod
    def get_account_session(cls, wallet_address: str) -> dict[str, Any]:
        key = f"{cls.prefix}{wallet_address}"
        res = cls._handle_request(name="user_info",method="post", url_path=f"/mall4cloud_user/ua/user/get_info_wallet_address" ,payload={"walletAddress":wallet_address},content_type = "application/json")
        logger.info(f"=== get_info_wallet_address: {res}")
        if res["status"] == "success" and res['data']['userId'] is not None and res['data']['token'] is not None:
            stored_account = {
                "user_id":res["data"]["userId"],
                "token": res["data"]["token"],
                "username": res["data"]["nickName"]
            }
            logger.info(f"=== Got account from stored_account: {stored_account}")
            return stored_account
        else:
           if res['data']['token'] is  None:
             loginres = cls._handle_request(name="login", method="post", url_path="/mall4cloud_auth/ua/login_chat",  payload={"principal": res['data']['nickName'], "credentials": "password", "sysType": 0}, 
             content_type="application/json")
             logger.info(f"=== loginres: {loginres}")
             if loginres["status"] == "success" and loginres['data']['userId'] is not None and loginres['data']['token'] is not None:
              stored_account = {
                "user_id":loginres["data"]["userId"],
                "token": loginres["data"]["token"],
                "username": loginres["data"]["userName"]
              }

              savetokenres = cls._handle_request(name="chatsavetoken", method="post", url_path="/mall4cloud_user/ua/user/chatsavetoken",  payload={"userId": loginres["data"]["userId"], "token": loginres["data"]["token"],"userName":"a","password":"d"},  
             content_type="application/json")
              logger.info(f"=== savetokenres: {savetokenres}")
              return stored_account
             else:
              logger.error(f"=== Failed to get account session for wallet_address: {wallet_address} with response: {res}")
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
                register_res = cls.register(wallet_address=wallet_address, username=username, password=password)
                if register_res["status"] == "success":
                    logger.info(f"=== Registered new username: {username}")
                res = cls.login(username=username, password=password)
                if res["status"] == "success":
                    user_id = res["data"]["id"]
                    username = res["data"]["username"]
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
            "userId": self.user_id,
            "consignee": address_name,
            "addr": address,
            "mobile": mobile,
            "default": True
        }
        return ShoppingMall._handle_request(name="create_user_address", method="post", url_path="/mall4cloud_user/user_addr/createUserAddress",
            payload=payload, content_type="application/json", token=self.token)
    
    def list_user_address(self) -> list[dict[str, Any]]:
        return ShoppingMall._handle_request(name="list_user_address", method="post", url_path=f"/mall4cloud_user/ua/user/useraddrlist", payload={"userId":self.user_id},content_type = "application/json",token=self.token)
    
    def create_order(self, address_name: str, address: str, mobile: str, product_id: int, quantity: int) -> dict[str, Any]:
        resp_address = self.list_user_address()
        default_address = None
        for address in resp_address["data"]:
            if address["consignee"] == address_name:
                default_address = address
                break
        if not default_address:
            resp_address = self.create_user_address(address_name, address, mobile)
            default_address = resp_address["data"]
        resp_spu = ShoppingMall._handle_request(name="prod_info", method="get", url_path="/mall4cloud_product/ua/spu/prod_info?spuId=" + str(product_id))

        logger.info(f"=== resp_spu: {resp_spu}")

        payload = {
            "shopCartItem":{
                "spuId": product_id,
                "skuId": resp_spu["data"]["skus"][0]["skuId"],
                "count":1,
                "shopId":324
            },
            "userId": self.user_id,
            "dvyType": 1,
            "addrId": default_address["addrId"]
        }
        return ShoppingMall._handle_request(name="create_order", method="post", url_path="/mall4cloud_order/a/order/ua/confirm_submit", 
            payload=payload, content_type="application/json", token=self.token)
    
    def update_order(self, order_id: str) -> dict[str, Any]:
        return ShoppingMall._handle_request(name="update_order", method="post", payload={"orderIds":[order_id]},
                                             url_path=f"/mall4cloud_payment/pay/paySuccess", token=self.token)
    
    def list_order(self) -> dict[str, Any]:
        return ShoppingMall._handle_request(name="list_order", method="get", url_path="/mall4cloud_order/p/myOrder/ua/search_order_userid_chat?pageNum=0&pageSize=100&token=" + str(self.token), token=self.token)