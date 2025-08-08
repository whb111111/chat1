from typing import Optional
from pydantic import BaseModel, HttpUrl, Field, field_validator
from datetime import datetime


class Track(BaseModel):
    time: datetime
    context: str
    ftime: Optional[datetime]
    area_code: Optional[str]
    area_name: Optional[str]
    status: Optional[str]


class Logistics(BaseModel):
    number: Optional[str] = Field("")
    name: Optional[str] = Field("")
    track: Optional[dict|Track]  # Track may be None if not shipped

    @field_validator('name', 'number', mode='before')
    @classmethod
    def convert_none_to_empty_str(cls, value):
        if value is None:
            return ""
        elif value is {}:
            return {}
        return value


class Details(BaseModel):
    name: str
    image_url: HttpUrl
    quantity: int
    order_time: datetime
    amount: float
    status: str


class Receiver(BaseModel):
    name: str
    address: str
    phone: str


class Order(BaseModel):
    id: str
    details: Details
    logistics: Logistics
    receiver: Receiver

if __name__ == "__main__":
    import json
    from urllib.parse import urljoin

    # item = {"id": 136, "order_time": "2025-08-07 22:36:38", "username": "34455@qq.com", "title": "iPhone 15 128GB", "price": "699", "cover": "/upload/cover/1754474980123.jpeg", "order_number": "zshop_1754577397985", "count": 1, "status": "Delivered", "pay_time": "2025-08-07T22:36:54.605871", "receiver_name": "ddd", "receiver_address": "nanjing", "receiver_phone": "+1(650)543-4800", "logistics_id": "-1", "logistics_name": None, "logistics_number": None, "logistics_track": "{}", "remark": None, "user": 52, "shop_product": 86}
    item = {"id": 136, "order_time": "2025-08-07 22:36:38", "username": "34455@qq.com", "title": "iPhone 15 128GB", "price": "699", "cover": "/upload/cover/1754474980123.jpeg", "order_number": "zshop_1754577397985", "count": 1, "status": "Delivered", "pay_time": "2025-08-07T22:36:54.605871", "receiver_name": "ddd", "receiver_address": "nanjing", "receiver_phone": "+1(650)543-4800", "logistics_id": "-1", "logistics_name": "中通快递", "logistics_number": "73565425926978", "logistics_track": "{'time': '2025-07-30 18:09:30', 'context': '【广州市】 快件已由 【等待入仓】 收取,如有疑问请电联派件业务员：13698576265，签收网点电话：18054256291，投诉电话：18054256291。感谢使用中通快递，期待再次为您服务！', 'ftime': '2025-07-30 18:09:30', 'areaCode': 'CN440118103000', 'areaName': '广东,广州市,增城区,中新镇', 'status': '签收'}", "remark": None, "user": 52, "shop_product": 86}
    track = json.loads(item["logistics_track"].replace("'", "\""))
    details = Details(name=item["title"], image_url=urljoin("http://zen7.com", item["cover"]),
                        quantity=item["count"], order_time=item["order_time"],
                        amount=item["price"], status=item["status"])
    print(details.model_dump())
    if track:
        track = Track(time=track["time"], context=track["context"], ftime=track["ftime"], 
                        area_code=track["areaCode"], area_name=track["areaName"], status=track["status"])
        print(track.model_dump())
    logistics = Logistics(number=item["logistics_number"], name=item["logistics_name"], track=track)
    print(logistics.model_dump())

    receiver = Receiver(name=item["receiver_name"], address=item["receiver_address"], phone=item["receiver_phone"])
    print(receiver.model_dump())
    order = Order(id=item["order_number"], details=details, logistics=logistics, receiver=receiver)
    print(order.model_dump())
