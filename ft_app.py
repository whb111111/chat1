from log import logger

from typing import Optional

from web3.auto import w3
from eth_account.messages import encode_defunct

from fastapi import FastAPI, Request, status, HTTPException
from fastapi.responses import JSONResponse, RedirectResponse

import jwt
import os
import uuid
import json

from dotenv import load_dotenv

import redis.asyncio as redis

from contextlib import asynccontextmanager

from chainlit.utils import mount_chainlit
from shopping_mall import ShoppingMall

def verify_signature_with_web3(address: str, message: str, signature: str):
    try:
        encoded_message = encode_defunct(text=message)
        recovered_address = w3.eth.account.recover_message(encoded_message, signature=signature)
        return recovered_address.lower() == address.lower()
    except Exception as e:
        logger.error(f"Signature verification failed: {e}")
        return False

load_dotenv()

REDIS_HOST = os.environ.get("REDIS_HOST", "120.133.37.233")
REDIS_PORT = os.environ.get("REDIS_PORT", 6379)
REDIS_DB = os.environ.get("REDIS_DB", 0)

redis_client: Optional[redis.Redis] = None

@asynccontextmanager
async def chainlit_lifespan(app: FastAPI):
    global redis_client
    redis_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB, decode_responses=True)
    try:
        await redis_client.ping()
        logger.info("Connected to Redis successfully.")
    except redis.ConnectionError as e:
        logger.error(f"Could not connect to Redis: {e}")
        raise RuntimeError("Failed to connect to Redis during startup.")
    yield
    if redis_client:
        await redis_client.close()
        logger.info("Redis connection closed.")

app = FastAPI(lifespan=chainlit_lifespan)

CHALLENGE_REDIS_PREFIX = "metamask:challenge:"
CHALLENGE_EXPIRY_SECONDS = 5 * 60

JWT_BLACKLIST_REDIS_PREFIX = "jwt:blacklist:"
JWT_BLACKLIST_EXPIRY_SECONDS = 3600

@app.get("/auth/challenge")
async def generate_challenge():
    if not redis_client:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Redis not connected.")
    challenge_id = str(uuid.uuid4())
    challenge_message = "Signed message to authenticate with Chainlit."
    await redis_client.setex(f"{CHALLENGE_REDIS_PREFIX}{challenge_id}", CHALLENGE_EXPIRY_SECONDS, challenge_message)
    logger.info(f"Generated challenge ID: {challenge_id}")
    return JSONResponse({
            "challenge_id": challenge_id,
            "challenge_message": challenge_message,
        },status_code=status.HTTP_200_OK)

@app.post("/auth/metamask")
async def authenticate_metamask(request: Request):
    try:
        data = await request.json()
        wallet_address = data.get("address")
        signature = data.get("signature")
        client_challenge_id = data.get("challenge_id")
        client_challenge_message = data.get("challenge_message")

        if not wallet_address or not signature:
            logger.error("Missing x-wallet-address or x-wallet-signature headers")
            return JSONResponse({"message": "Invalid authentication data."}, status_code=status.HTTP_400_BAD_REQUEST)
        
        if not client_challenge_id or not client_challenge_message:
            return JSONResponse({"message": "Challenge ID or message missing."}, status_code=status.HTTP_400_BAD_REQUEST)
        
        stored_challenge_message = await redis_client.get(f"{CHALLENGE_REDIS_PREFIX}{client_challenge_id}")

        if not stored_challenge_message:
            return JSONResponse({"message": "Invalid or expired challenge ID."}, status_code=status.HTTP_401_UNAUTHORIZED)

        if stored_challenge_message != client_challenge_message:
            return JSONResponse({"message": "Challenge message mismatch."}, status_code=status.HTTP_401_UNAUTHORIZED)
        
        if not wallet_address or not signature:
            return JSONResponse({"message": "Authentication failed: Invalid signature or wallet address."}, status_code=status.HTTP_401_UNAUTHORIZED)

        if verify_signature_with_web3(wallet_address, client_challenge_message, signature):
            auth_secret = os.environ.get("CHAINLIT_AUTH_SECRET")
            if not auth_secret:
                logger.error("CHAILIT_AUTH_SECRET not set.")
                return JSONResponse({"message": "Server configration error: Authentication secret missing."}, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)
            
            token_payload = {"sub": wallet_address, "wallet_type": "metamask"}
            token = jwt.encode(token_payload, auth_secret, algorithm="HS256")
        
            logger.info(f"MetaMask user authenticated: {wallet_address}")
            redirect_response = RedirectResponse(url="/", status_code=status.HTTP_302_FOUND)

            # Set the HTTP-only cookie
            redirect_response.set_cookie(
                key="cl_metamask_token",  # Name of your authentication cookie
                value=token,
                httponly=True,            # JavaScript cannot access this cookie (secure!)
                secure=os.environ.get("ENV") == "production", # Only send over HTTPS in production
                samesite="Lax",           # Or "Strict" for stronger CSRF protection; "None" needs secure=True
                max_age=3600,             # Cookie expires in 1 hour
                path="/"                  # Available across the entire domain
            )
            logger.info(f"User {wallet_address} authenticated successfully. Setting cookie and redirecting.")
            return redirect_response
        else:
            logger.error(f"MetaMask authentication failed for {wallet_address}")
            return JSONResponse({"message": "Signature verification failed."}, status_code=401)
    except Exception as e:
        return JSONResponse({"message": f"Internal server error: {e}"}, status_code=500)

@app.post("/mall/user/register")
async def mall_user_register(request: Request):
    try:
        data = await request.json()
        wallet_address = data["wallet_address"]
        email = data["email"]
        password = data["password"]
        
        user_exists_resp = ShoppingMall.user_exists(wallet_address=wallet_address)
        if user_exists_resp["status"] == "success" and user_exists_resp["data"]["userId"] is not None:
            return {"status": "failed", "msg": f"User: {email} already exists."}
        
        session_state = ShoppingMall.session_aware(wallet_address=wallet_address, username=email, password=password)
        if session_state:
            logger.info(f"Registered user_id: {session_state.user_id}, token: {session_state.token}")
            return {"status": "success", "user_id": session_state.user_id, "token": session_state.token}
        return {"status": "failed", "msg": "Failed to register user."}
    except Exception as e:
        logger.error(f"Failed to request to register mall user.")

@app.get("/mall/user/register")
async def is_user_registered(request: Request):
    try:
        wallet_address = request.query_params.get("wallet_address")
        logger.info(f"Check wallet_address: {wallet_address} if already registered.")
        mall_account_session = ShoppingMall.get_account_session(wallet_address=wallet_address)
        if mall_account_session:
            # Try to produce a JSON-serializable representation of the session
            if isinstance(mall_account_session, dict):
                session_data = mall_account_session
            elif hasattr(mall_account_session, "__dict__"):
                session_data = vars(mall_account_session)
            else:
                session_data = {"value": str(mall_account_session)}
            return {"is_registered": True, "mall_account_session": session_data}
        return {"is_registered": False}
    except Exception as e:
        logger.error(f"Failed to request to check register user.")

@app.get("/mall/user/address")
async def list_user_address(request: Request):
    try:
        wallet_address = request.query_params.get("wallet_address")
        logger.info(f"List user address by wallet_address: {wallet_address}")
        res = ShoppingMall.session_aware(wallet_address=wallet_address).list_user_address()
        if res["status"] == "success":
            return res["data"]
        else:
            return {"status": "failed", "msg": res["msg"]}
    except Exception as e:
         logger.error(f"Failed to request to list user address.")

@app.post("/mall/user/address")
async def create_user_address(request: Request):
    try:
        data = await request.json()
        wallet_address = data["wallet_address"]
        address_name = data["address_name"]
        address = data["address"]
        mobile = data["mobile"]
        logger.info(f"Create user address by wallet_address: {wallet_address}")
        res = ShoppingMall.session_aware(wallet_address=wallet_address
                ).create_user_address(address_name, address, mobile)
        if res["status"] == "success":
            return res["data"]
        else:
            return {"status": "failed", "msg": res["msg"]}
    except Exception as e:
        logger.error(f"Failed to request to create user address.")

@app.put("/front/set_status")
async def set_frontcomp_status(request: Request):
    try:
        data = await request.json()
        wallet_address = data.get("wallet_address")
        status = data.get("status")
        
        if not wallet_address:
            return JSONResponse({"error": "wallet_address is required"}, status_code=400)
        
        logger.info(f"check_status by wallet_address: {wallet_address}")
        await redis_client.set(f"check_status_{wallet_address}", status or "")
        logger.info(f"check_status status: {status}")
        
        return {"success": True}
    except Exception as e:
        logger.error(f"Failed to set_frontcomp_status errors: {e}")
        return JSONResponse({"error": str(e)}, status_code=500)

@app.get("/front/get_status")
async def get_frontcomp_status(request: Request):
    status_value = None
    try:
        wallet_address = request.query_params.get("wallet_address")
        
        if not wallet_address:
            return JSONResponse({"error": "wallet_address is required"}, status_code=400)
        
        logger.info(f"check_status by wallet_address: {wallet_address}")
        status_value = await redis_client.get(f"check_status_{wallet_address}")
        logger.info(f"check_status status: {status_value}")
        
        return {"status": status_value}
    except Exception as e:
        logger.error(f"Failed to get_frontcomp_status errors: {e}")
        return JSONResponse({"error": str(e)}, status_code=500)

@app.get("/front/search_products_by_props")
async def search_products_by_props(request: Request):
    try:
        # 优先从 header 获取 wallet_address，如果没有则从 query 参数获取
        wallet_address = request.headers.get("Authorization")
        if not wallet_address:
            return JSONResponse({"error": "wallet_address is required"}, status_code=400)
        prop = request.query_params.get("prop")
        if not prop:
            return JSONResponse({"error": "prop is required"}, status_code=400)
        
        value = request.query_params.get("value")
        if not value:
            return JSONResponse({"error": "value is required"}, status_code=400)

        choisen_spu_ids = []
        choisen_spu_ids_str = ""
        if wallet_address:
            choisen_spu_ids_str = await redis_client.get("choosen_spu_ids_" + wallet_address)
            logger.info(f"search_products_by_props choisen_spu_ids_str: {choisen_spu_ids_str}")
            choisen_spu_ids = json.loads(choisen_spu_ids_str) if choisen_spu_ids_str else []

        logger.info(f"search_products_by_props:spuids {choisen_spu_ids} prop {prop} value {value}")
        items = await ShoppingMall.search_products_by_props(choisen_spu_ids, prop, value, field_list=["spuId", "spuName", "mainImgUrl", "priceFee", "props"])
        logger.info(f"search_products_by_props choisen_spu_ids_str: {choisen_spu_ids_str}")
        result_items = []

        for item in items:
            spu_id = item.get("spuId", "")
            item_temp ={}
            item_temp["id"] = spu_id
            item_temp["image_url"] = item.get("mainImgUrl", "")
            item_temp["name"] = item.get("spuName", "")
            item_temp["price"] = item.get("priceFee", "")
            item_temp["props"] = item.get("props", [])
            result_items.append(item_temp)

        result = {"items": result_items}
        logger.info(f"search_products_by_props result_items: {result}")

        return JSONResponse(result)
    except Exception as e:
        logger.error(f"Failed to get_frontcomp_status errors: {e}")
        return JSONResponse({"error": str(e)}, status_code=500)    
    
@app.post("/front/create_order_manual")
async def create_order_manual(request: Request):
    try:
        

        order_data = await request.json()
        address_name = order_data.get("address_name")
        address = order_data.get("address")
        mobile = order_data.get("mobile")
        product_id = order_data.get("product_id")
        wallet_address = order_data.get("wallet_address")
        token = order_data.get("token")
        order_id = order_data.get("orderId")

        logger.info(f"create_order_manual by order_data: {order_data}")

        # Call the appropriate service to create the order
        result =  ShoppingMall.create_order_manual_v1(address_name, address, mobile, product_id, 1, wallet_address, token, order_id)
        logger.info(f"create_order_manual result: {result}")

        return JSONResponse(result)
    except Exception as e:
        logger.error(f"Failed to create_order_manual errors: {e}")
        return JSONResponse({"error": str(e)}, status_code=500)

mount_chainlit(app=app, target="main.py", path="/")