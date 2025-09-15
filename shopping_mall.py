from log import logger
from typing import Any
import requests
from urllib.parse import urljoin
import json
import asyncio
import httpx
import chainlit as cl
from dotenv import load_dotenv
from typing import Optional, Any
import os
import redis
from requests.auth import HTTPBasicAuth
from orderstatusanalyzer import OrderStatusAnalyzer
import time
load_dotenv()

REDIS_HOST = os.environ.get("REDIS_HOST", "120.133.37.233")
REDIS_PORT = os.environ.get("REDIS_PORT", 6379)
REDIS_DB = os.environ.get("REDIS_DB", 0)
MALL_API_BASE_URL = os.environ.get("MALL_API_BASE_URL")
MALL_ES_BASE_URL = os.environ.get("MALL_ES_BASE_URL")

redis_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB, decode_responses=True)

class ShoppingMall:
   
    base_url: str = MALL_API_BASE_URL
    prefix: str = "mall_"

    @classmethod
    def mart_item_adapter(cls, spuId: str) -> dict[str, Any]:
        base_url = MALL_API_BASE_URL

        request_url = f"{MALL_ES_BASE_URL}/products_full_index_v1/_search?q=spuId:{spuId}&pretty"
        res = requests.get(request_url, auth=HTTPBasicAuth('elastic', 'zen7.0804'))
        #res = requests.get(request_url)
        logger.info(f"requested url: {request_url} with status: ")
        if res.ok:
            content = res.content.decode("utf-8")
            data = json.loads(content)
            item_info = {"id": spuId}
            payload =  data['hits']['hits'][0]['_source']
            item_info["shopId"] = payload["shopId"]
            item_info["brand"] = payload["brandName"]
            item_info["name"] = payload["spuName"]
            item_info["model"] = payload["model"]
            item_info["description"] = payload["spuName"]
            item_info["type"] = payload["brandName"]
            item_info["price"] = payload["priceFee"]
            item_info["shop"] = payload["shopName"]
            item_info["thumbnail"] = os.path.basename(payload["mainImgUrl"])
            item_info["image_url"] = urljoin(base_url, payload["mainImgUrl"])
            item_info["skuId"] = payload["skus"][0]["skuId"] if "skus" in payload and len(payload["skus"]) > 0 else None
            item_info["stock"] = payload["skus"][0]["stock"] if "skus" in payload and len(payload["skus"]) > 0 else 0
            item_info["categoryId"] = payload["categoryId"] if "categoryId" in payload else None
            item_info["categoryName"] = payload["categoryName"] if "categoryName" in payload else None    
            logger.info(f"item_attr_list props: {payload['props']}")
            item_attr_list = payload['props']
            specs = {}

            # 如果是 dict（如 {'颜色': ['红', '蓝'], ...}），转为 name-value 结构
            if isinstance(item_attr_list, dict):
                for key, values in item_attr_list.items():
                    # values 可能是列表或单个值
                    if isinstance(values, list):
                        specs[key] = ", ".join(str(v) for v in values)
                    else:
                        specs[key] = str(values)
            elif isinstance(item_attr_list, list):
                for item_attr in item_attr_list:
                    key = item_attr.get("name")
                    val = item_attr.get("value")
                    specs[key] = val
            else:
                logger.warning(f"Unknown props type: {type(item_attr_list)}")

            item_info["specs"] = specs
            logger.info(f"item_info in mart_adapter: {item_info}")
            return item_info
        else:
            raise RuntimeError(f"Failed to request api: {request_url} with status code: {res.status_code}")


    @classmethod
    def get_product_full_properties(cls, categoryId: str) -> dict[str, Any]:
        base_url = MALL_API_BASE_URL

        request_url = f"{MALL_ES_BASE_URL}/category_attr_index2/_search?q=category_id:{categoryId}&pretty"
        res = requests.get(request_url, auth=HTTPBasicAuth('elastic', 'zen7.0804'))
        #res = requests.get(request_url)
        logger.info(f"requested url: {request_url} with status: ")
        if res.ok:
            content = res.content.decode("utf-8")
            data = json.loads(content)
            category_properties =  data['hits']['hits'][0]['_source']
            logger.info(f"get_product_full_properties: {category_properties}")
            return category_properties
        else:
            raise RuntimeError(f"Failed to request api: {request_url} with status code: {res.status_code}")

    @classmethod
    async def search_products_by_props(cls, chosen_spu_ids, query_data: dict, field_list: Optional[list[str]] = None):
        url = f"{MALL_ES_BASE_URL}/products_full_index_v1/_search"
        spu_id_query = " OR ".join([f"{spuId}" for spuId in chosen_spu_ids])

        # 构建 props 查询部分
        props_query_parts = []
        for prop, values in query_data.items():
            if values:
                # 多个 value 用 OR 连接，单个 value 也适用
                value_query = " OR ".join([f'"{value}"' for value in values])
                props_query_parts.append(f'AND props.{prop}:({value_query})')
        props_query = " ".join(props_query_parts)

        params = {
            "q": f'spuId:({spu_id_query}) {props_query}',
            "pretty": "true",
            "size": 100
        }
        logger.info(f"search_products_by_props: params {params}")
        try:
            async with httpx.AsyncClient(auth=("elastic", "zen7.0804"), timeout=10.0) as client:
                resp = await client.get(url, params=params)

            if resp.status_code == 200:
                data = resp.json()
                max_score = data["hits"]["max_score"]
                hits = data["hits"]["hits"]
                results = []

                if hits:
                    logger.info(f"hits: {hits}")
                    for row in hits:
                        score = row["_score"]
                        logger.info(f"Max score: {max_score}, current score: {score}")


                        record = row["_source"]
                        attributes_raw = record.get("attributes_data")

                        if attributes_raw:
                            try:
                                attributes = json.loads(attributes_raw)
                                record["attributes_data"] = attributes
                            except json.JSONDecodeError:
                                logger.warning(f"Invalid JSON in attributes_data: {attributes_raw}")
                                record["attributes_data"] = []
                        else:
                            record["attributes_data"] = []

                        logger.info(f"field_list: {field_list}")
                        if field_list:
                            item_store = {}
                            for field in field_list:
                                if field == "priceFee":
                                    item_store[field] = float(record[field])
                                else:
                                    item_store[field] = record[field]
                            logger.info(f"Item store: {item_store}")
                            results.append(item_store)
                        else:
                            results.append(record)

                        logger.info(f"Query results: {results}")
                return results
            else:
                logger.error(f"Failed to request search products API with status code: {resp.status_code}")

        except httpx.RequestError as e:
            logger.error(f"HTTP request error occurred: {e}")

        return []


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
                    return cls(user_id, token,username)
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
        res = cls._handle_request(name="user_info",method="post", url_path=f"/mall4cloud_user/ua/user/get_info_wallet_address" ,payload={"walletAddress":wallet_address},content_type = "application/json")
        logger.info(f"=== get_info_wallet_address: {res}")
        #已注册并登录了
        if res["status"] == "success" and res['data']['userId'] is not None and res['data']['token'] is not None: 
            stored_account = {
                "user_id":res["data"]["userId"],
                "token": res["data"]["token"],
                "username": res["data"]["nickName"]
            }
            logger.info(f"=== Got account from stored_account: {stored_account}")
            return stored_account
        else:
           #已注册没有登录
           if res['data']['userId'] is not None and res['data']['token'] is  None:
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
             #没有注册
             else:
              logger.error(f"=== Failed to get account session for wallet_address: {wallet_address} with response: {res}")
              return None
        return None
 
    @classmethod
    def session_aware(cls, wallet_address: str, username: str = None, password: str = None):
        try:
            account_session = cls.get_account_session(wallet_address)
            if account_session:
                user_id = account_session["user_id"]
                token = account_session["token"]
                username = account_session["username"]
                return cls(user_id, token, username)
            else:
                # First try to derive session only via wallet lookup
                session = cls.session_from_wallet(wallet_address)
                if session:
                    username = session["username"]
                    payload = {"user_id": user_id, "username": username, "token": token}
                    key = f"{cls.prefix}{wallet_address}"
                    redis_client.set(key, json.dumps(payload))
                    logger.info(f"=== Got user_id: {user_id}, username: {username}, token: {token} for session aware.")
                    return session
                else:
                    logger.error(f"=== Failed to request session aware user: {wallet_address} ")
                    return None
        except RuntimeError as e:
            logger.error(f"=== Failed to get session info with wallet_address: {wallet_address} as {e}")
            None

    def __init__(self, user_id: int, token: str, username : str):
        self.user_id = user_id
        self.token = token
        self.username = username

    @classmethod
    def create_user_address(self, user_id: int, address_name: str, address: str, mobile: str, token: str) -> dict[str, Any]:
        payload = {
            "userId": user_id or self.user_id ,
            "consignee": address_name,
            "addr": address,
            "mobile": mobile,
            "default": True
        }
        return ShoppingMall._handle_request(name="create_user_address", method="post", url_path="/mall4cloud_user/user_addr/createUserAddress",
            payload=payload, content_type="application/json", token= token or self.token)

    @classmethod
    def list_user_address(self) -> list[dict[str, Any]]:
        return ShoppingMall._handle_request(name="list_user_address", method="post", url_path=f"/mall4cloud_user/ua/user/useraddrlist", payload={"userId":self.user_id},content_type = "application/json",token=self.token)
   
    @classmethod
    def list_user_address_v1(cls, wallet_address: str, token: str) -> list[dict[str, Any]]:
        # 先查用户信息
        user_info = cls.get_account_session(wallet_address)
        cl.user_session.set("user_register_user_info", user_info)
        if not user_info or not user_info.get("user_id"):
            logger.error(f"Cannot get user_id for wallet_address: {wallet_address}")
            return []
        user_id = user_info["user_id"]
        return cls._handle_request(
            name="list_user_address",
            method="post",
            url_path="/mall4cloud_user/ua/user/useraddrlist",
            payload={"userId":user_id},
            content_type="application/json",
            token=token
        )
    
    @classmethod
    def create_order(self, chosen_product: dict[str, Any], chosen_address: dict[str, Any], token: str) -> dict[str, Any]:
        logger.info(f"=== create_order: chosen_product={chosen_product}, chosen_address={chosen_address}, token={token}")
        addrId = chosen_address.get("addrId")
        address_name = chosen_address.get("consignee")
        address = chosen_address.get("addr")
        mobile = chosen_address.get("mobile")
        product_id = chosen_product.get("spuId")
        sku_id = chosen_product.get("sku_id", 0)
        count = chosen_product.get("count", 1)
        shop_id = chosen_product.get("shop_id", 0)
        token = token if token else self.token
        logger.info(f"=== create_order: addrId={addrId}, address_name={address_name}, address={address}, mobile={mobile}, product_id={product_id}, sku_id={sku_id}, shop_id={shop_id}, token={token}")
        #resp_spu = ShoppingMall._handle_request(name="prod_info", method="get", url_path="/mall4cloud_product/ua/spu/prod_info?spuId=" + str(product_id))

        #logger.info(f"=== resp_spu: {resp_spu}")
        user_register_info = cl.user_session.get("user_register_user_info") 
        logger.info(f"=== create_order: user_register_info={user_register_info}")
        userId = None
        if user_register_info and isinstance(user_register_info, dict):
            userId = user_register_info.get("user_id")
        if not userId or not token:
            user = cl.user_session.get("user")
            if user and hasattr(user, "identifier"):
                res = ShoppingMall.user_exists(user.identifier)
                if res and res.get("status") == "success" and res.get("data"):
                    user_data = res["data"]
                    userId = user_data.get("id") or user_data.get("userId")
                    token = user_data.get("token")
            
        payload = {
            "shopCartItem":{
                "spuId": product_id,
                "skuId": sku_id,
                "count": count,
                "shopId":shop_id
            },
            "userId": userId,
            "dvyType": 1, 
            "addrId": addrId
        }
        logger.info(f"create_order payload: {payload}")
        return ShoppingMall._handle_request(name="create_order", method="post", url_path="/mall4cloud_order/a/order/ua/confirm_submit", 
            payload=payload, content_type="application/json", token=token)
    


    def update_order(self, order_id: str) -> dict[str, Any]:
        return ShoppingMall._handle_request(name="update_order", method="post", payload={"orderIds":[order_id]},
                                             url_path=f"/mall4cloud_payment/pay/paySuccess", token=self.token)
    
    def list_order(self) -> dict[str, Any]:
        status =  self.get_order_status_from_question()
        return ShoppingMall._handle_request(
            name="list_order",
            method="get",
            url_path=f"/mall4cloud_order/p/myOrder/ua/search_order_userid_chat?status={status}&pageNum=0&pageSize=100&token={self.token}",
            token=self.token
        )
    
    def get_order_status_from_question(self) -> int:
        question = cl.user_session.get("pending_buy_question")
        if not question or not isinstance(question, str):
            logger.error("No valid pending_buy_question found in user_session.")
            return 0
        q = question.lower()
        # 快速匹配不成功，尝试LLM精确分析
        status =  OrderStatusAnalyzer().get_order_status_from_question(q)
        return status
    
    @classmethod
    def get_category_props(self, categoryIds: list) -> list:
        try:
            category_props = []
            for categoryId in categoryIds:
                if not categoryId:
                    continue
                    
                try:
                    category_prop = self.get_product_full_properties(categoryId)
                    if category_prop:  # 确保返回的数据有效
                        category_props.append(category_prop)
                        logger.info(f"Successfully got properties for categoryId {categoryId}")
                        break  # 找到一个有效的分类属性后就停止
                except Exception as e:
                    logger.warning(f"Failed to get properties for categoryId {categoryId}: {e}")
                    continue
                    
            return category_props
        except Exception as e:
            logger.error(f"Unexpected error in get_category_props: {e}")
            return []

if __name__ == "__main__":
    resp = redis_client.get("mall_0x840708dafdf68f8a66ea822b93b8b7dadc3010f5_18")
    logger.info(f"Resp: {resp}")


