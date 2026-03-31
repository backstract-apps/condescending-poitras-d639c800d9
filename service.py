from sqlalchemy.orm import Session, aliased
from database import SessionLocal
from sqlalchemy import and_, or_
from typing import *
from fastapi import Request, UploadFile, HTTPException, status
from fastapi.responses import RedirectResponse
import models, schemas
import boto3
import jwt
from datetime import datetime
import requests
import math
import os
import random
import asyncio
from pathlib import Path
from dotenv import load_dotenv
from agents import RunConfig, ModelSettings, InputGuardrail, OutputGuardrail
from agent_manager import (
    AgentManager,
    get_provider_client,
    MaysonAgentModelProvider,
    run_agent_query,
    AgentBaseDto,
    create_agent,
    guardrail_pii,
    guardrail_profanity,
    guardrail_length,
    guardrail_violence,
    guardrail_latency,
    tool_scraper,
    tool_reader,
    tool_weather,
    tool_summarize,
    tool_checker,
    tool_csv,
)


load_dotenv()


def convert_to_datetime(date_string):
    if date_string is None:
        return datetime.now()
    if not date_string.strip():
        return datetime.now()
    if "T" in date_string:
        try:
            return datetime.fromisoformat(date_string.replace("Z", "+00:00"))
        except ValueError:
            date_part = date_string.split("T")[0]
            try:
                return datetime.strptime(date_part, "%Y-%m-%d")
            except ValueError:
                return datetime.now()
    else:
        # Try to determine format based on first segment
        parts = date_string.split("-")
        if len(parts[0]) == 4:
            # Likely YYYY-MM-DD format
            try:
                return datetime.strptime(date_string, "%Y-%m-%d")
            except ValueError:
                return datetime.now()

        # Try DD-MM-YYYY format
        try:
            return datetime.strptime(date_string, "%d-%m-%Y")
        except ValueError:
            return datetime.now()

        # Fallback: try YYYY-MM-DD if not already tried
        if len(parts[0]) != 4:
            try:
                return datetime.strptime(date_string, "%Y-%m-%d")
            except ValueError:
                return datetime.now()

        return datetime.now()


async def get_platform_auth_package_mayson_sso_auth_callback(
    request: Request, db: Session
):

    user_identity: str = "i"

    user_password: str = "top_secret_area_51"

    from passlib.hash import md5_crypt

    encrypt_pass = md5_crypt.hash(user_password)

    # get user email from request

    try:
        param_obj = dict(request.query_params)

        not_found_page = "https://mayson.dev/not-found"
        user_identity = param_obj.get(
            "user_email", "no-user-identity-received-from-backend"
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, str(e))

    record_to_be_added = {"email": user_identity, "password": encrypt_pass}
    new_users = models.Users(**record_to_be_added)
    db.add(new_users)
    db.commit()
    # db.refresh(new_users)
    post_user_record = new_users.to_dict()

    query = db.query(models.Users)
    query = query.filter(and_(models.Users.email == user_identity))

    user_record = query.first()

    user_record = (
        (
            user_record.to_dict()
            if hasattr(user_record, "to_dict")
            else vars(user_record)
        )
        if user_record
        else user_record
    )

    import jwt
    from datetime import timezone

    secret_key = """Pdm2yOyzbJkxHtnY5I6ojdsf9nggsWMk88vDs4xDnzE="""
    bs_jwt_payload = {
        "exp": int(datetime.now(timezone.utc).timestamp() + 86400),
        "data": user_record,
    }

    generated_jwt = jwt.encode(bs_jwt_payload, secret_key, algorithm="HS256")

    # define client

    try:
        request_token = generated_jwt or "no-generated-jwt"
        request_provider = param_obj.get("provider", "no-provider-from-backend")
        final_url = f'{param_obj.get("frontend-redirect", not_found_page)}?token={request_token}&provider={request_provider}'

        return RedirectResponse(url=final_url)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, str(e))

    res = {
        "status": 200,
        "message": "The request has been successfully processed",
        "data": {"message": "success_response"},
    }
    return res


async def post_platform_auth_package_mayson_auth_user_register(
    request: Request,
    db: Session,
    raw_data: schemas.PostPlatformAuthPackageMaysonAuthUserRegister,
):
    email: str = raw_data.email
    password: str = raw_data.password

    query = db.query(models.Users)
    query = query.filter(and_(models.Users.email == email))

    existing_record = query.first()

    existing_record = (
        (
            existing_record.to_dict()
            if hasattr(existing_record, "to_dict")
            else vars(existing_record)
        )
        if existing_record
        else existing_record
    )

    if existing_record:

        raise HTTPException(status_code=400, detail="User already exists.")
    else:
        pass

    from passlib.hash import md5_crypt

    encrypt_pass = md5_crypt.hash(password)

    record_to_be_added = {"email": email, "password": encrypt_pass}
    new_users = models.Users(**record_to_be_added)
    db.add(new_users)
    db.commit()
    # db.refresh(new_users)
    post_user_record = new_users.to_dict()

    res = {"status": 200, "message": "User registered successfully", "data": {}}
    return res


async def get_categories(request: Request, db: Session):

    query = db.query(models.Categories)

    categories_all = query.all()
    categories_all = (
        [new_data.to_dict() for new_data in categories_all]
        if categories_all
        else categories_all
    )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"categories_all": categories_all},
    }
    return res


async def get_categories_id(request: Request, db: Session, id: Union[int, float]):

    query = db.query(models.Categories)
    query = query.filter(and_(models.Categories.id == id))

    categories_one = query.first()

    categories_one = (
        (
            categories_one.to_dict()
            if hasattr(categories_one, "to_dict")
            else vars(categories_one)
        )
        if categories_one
        else categories_one
    )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"categories_one": categories_one},
    }
    return res


async def post_categories(
    request: Request,
    db: Session,
    raw_data: schemas.PostCategories,
):
    restaurant_id: Union[int, float] = raw_data.restaurant_id
    name: str = raw_data.name
    display_order: Union[int, float] = raw_data.display_order
    created_at_dt: str = convert_to_datetime(raw_data.created_at_dt)

    record_to_be_added = {
        "name": name,
        "created_at_dt": created_at_dt,
        "display_order": display_order,
        "restaurant_id": restaurant_id,
    }
    new_categories = models.Categories(**record_to_be_added)
    db.add(new_categories)
    db.commit()
    # db.refresh(new_categories)
    categories_inserted_record = new_categories.to_dict()

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"categories_inserted_record": categories_inserted_record},
    }
    return res


async def put_categories_id(
    request: Request,
    db: Session,
    raw_data: schemas.PutCategoriesId,
):
    id: Union[int, float] = raw_data.id
    restaurant_id: Union[int, float] = raw_data.restaurant_id
    name: str = raw_data.name
    display_order: Union[int, float] = raw_data.display_order
    created_at_dt: str = convert_to_datetime(raw_data.created_at_dt)

    query = db.query(models.Categories)
    query = query.filter(and_(models.Categories.id == id))
    categories_edited_record = query.first()

    if categories_edited_record:
        for key, value in {
            "id": id,
            "name": name,
            "created_at_dt": created_at_dt,
            "display_order": display_order,
            "restaurant_id": restaurant_id,
        }.items():
            setattr(categories_edited_record, key, value)

        db.commit()

        # db.refresh(categories_edited_record)

        categories_edited_record = (
            categories_edited_record.to_dict()
            if hasattr(categories_edited_record, "to_dict")
            else vars(categories_edited_record)
        )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"categories_edited_record": categories_edited_record},
    }
    return res


async def delete_categories_id(request: Request, db: Session, id: Union[int, float]):

    query = db.query(models.Categories)
    query = query.filter(and_(models.Categories.id == id))

    record_to_delete = query.first()
    if record_to_delete:
        db.delete(record_to_delete)
        db.commit()
        categories_deleted = record_to_delete.to_dict()
    else:
        categories_deleted = record_to_delete

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"categories_deleted": categories_deleted},
    }
    return res


async def get_platform_auth_package_mayson_sso_auth_login_google(
    request: Request, db: Session
):

    # define client

    try:
        import httpx

        async def google_login():
            async with httpx.AsyncClient() as client:
                headers = {
                    "Authorization": "Bearer v4.public.eyJlbWFpbF9pZCI6ICJzaHZhbXRlc3RpbmcwMTExMTExQHlvcG1haWwuY29tIiwgInVzZXJfaWQiOiAiNzZhMmYxOTdmNGU1NGZmNThmM2Q3ZWRiOTg4OGZhYjMiLCAib3JnX2lkIjogIk5BIiwgInN0YXRlIjogInNpZ251cCIsICJyb2xlX25hbWUiOiAiTkEiLCAicm9sZV9pZCI6ICJOQSIsICJwbGFuX2lkIjogIjEwMSIsICJhY2NvdW50X3ZlcmlmaWVkIjogIjEiLCAiYWNjb3VudF9zdGF0dXMiOiAiMCIsICJ1c2VyX25hbWUiOiAiNzZhMmYxOTdmNGU1NGZmNThmM2Q3ZWRiOTg4OGZhYjMiLCAic2lnbnVwX3F1ZXN0aW9uIjogMCwgInRva2VuX2xpbWl0IjogbnVsbCwgInRva2VuX3R5cGUiOiAiYWNjZXNzIiwgImV4cCI6IDE3NzU1NTg2NjUsICJleHBpcnlfdGltZSI6IDE3NzU1NTg2NjV9xb6xb286yA553oMreW-K40d4CSEp_j8VMwN0KFzlUamJKVccupeelzHeVrGovdUb1yU-MOk1-URcaUHqOUIPDw",
                    "Content-Type": "application/json",
                }

                res = await client.get(
                    "https://api.beemerbenzbentley.site/sigma/api/v1/sso/auth/google/login?collection_id=coll_fa3803bf27724be6a70a1321802574cd",
                    headers=headers,
                )

            res.raise_for_status()

            try:
                response_obj = dict(res.json())
                final_url = response_obj.get("value")
                return final_url
            except Exception as e:
                return f"https://mayson.dev/not-found?reason={str(e)}"

        return RedirectResponse(url=await google_login())
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, str(e))

    res = {
        "status": 200,
        "message": "The request has been successfully processed",
        "data": {"message": "success_response"},
    }
    return res


async def get_restaurants(request: Request, db: Session):

    query = db.query(models.Restaurants)

    restaurants_all = query.all()
    restaurants_all = (
        [new_data.to_dict() for new_data in restaurants_all]
        if restaurants_all
        else restaurants_all
    )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"restaurants_all": restaurants_all},
    }
    return res


async def get_restaurants_id(request: Request, db: Session, id: Union[int, float]):

    query = db.query(models.Restaurants)
    query = query.filter(and_(models.Restaurants.id == id))

    restaurants_one = query.first()

    restaurants_one = (
        (
            restaurants_one.to_dict()
            if hasattr(restaurants_one, "to_dict")
            else vars(restaurants_one)
        )
        if restaurants_one
        else restaurants_one
    )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"restaurants_one": restaurants_one},
    }
    return res


async def post_restaurants(
    request: Request,
    db: Session,
    raw_data: schemas.PostRestaurants,
):
    name: str = raw_data.name
    rating: float = raw_data.rating
    image_url: str = raw_data.image_url
    created_at_dt: str = convert_to_datetime(raw_data.created_at_dt)

    record_to_be_added = {
        "name": name,
        "rating": rating,
        "image_url": image_url,
        "created_at_dt": created_at_dt,
    }
    new_restaurants = models.Restaurants(**record_to_be_added)
    db.add(new_restaurants)
    db.commit()
    # db.refresh(new_restaurants)
    restaurants_inserted_record = new_restaurants.to_dict()

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"restaurants_inserted_record": restaurants_inserted_record},
    }
    return res


async def put_restaurants_id(
    request: Request,
    db: Session,
    raw_data: schemas.PutRestaurantsId,
):
    id: Union[int, float] = raw_data.id
    name: str = raw_data.name
    rating: float = raw_data.rating
    image_url: str = raw_data.image_url
    created_at_dt: str = convert_to_datetime(raw_data.created_at_dt)

    query = db.query(models.Restaurants)
    query = query.filter(and_(models.Restaurants.id == id))
    restaurants_edited_record = query.first()

    if restaurants_edited_record:
        for key, value in {
            "id": id,
            "name": name,
            "rating": rating,
            "image_url": image_url,
            "created_at_dt": created_at_dt,
        }.items():
            setattr(restaurants_edited_record, key, value)

        db.commit()

        # db.refresh(restaurants_edited_record)

        restaurants_edited_record = (
            restaurants_edited_record.to_dict()
            if hasattr(restaurants_edited_record, "to_dict")
            else vars(restaurants_edited_record)
        )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"restaurants_edited_record": restaurants_edited_record},
    }
    return res


async def get_menu_items(request: Request, db: Session):

    query = db.query(models.MenuItems)

    menu_items_all = query.all()
    menu_items_all = (
        [new_data.to_dict() for new_data in menu_items_all]
        if menu_items_all
        else menu_items_all
    )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"menu_items_all": menu_items_all},
    }
    return res


async def get_menu_items_id(request: Request, db: Session, id: Union[int, float]):

    query = db.query(models.MenuItems)
    query = query.filter(and_(models.MenuItems.id == id))

    menu_items_one = query.first()

    menu_items_one = (
        (
            menu_items_one.to_dict()
            if hasattr(menu_items_one, "to_dict")
            else vars(menu_items_one)
        )
        if menu_items_one
        else menu_items_one
    )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"menu_items_one": menu_items_one},
    }
    return res


async def post_menu_items(
    request: Request,
    db: Session,
    raw_data: schemas.PostMenuItems,
):
    category_id: Union[int, float] = raw_data.category_id
    name: str = raw_data.name
    price: float = raw_data.price
    is_veg: Union[int, float] = raw_data.is_veg
    created_at_dt: str = convert_to_datetime(raw_data.created_at_dt)

    record_to_be_added = {
        "name": name,
        "price": price,
        "is_veg": is_veg,
        "category_id": category_id,
        "created_at_dt": created_at_dt,
    }
    new_menu_items = models.MenuItems(**record_to_be_added)
    db.add(new_menu_items)
    db.commit()
    # db.refresh(new_menu_items)
    menu_items_inserted_record = new_menu_items.to_dict()

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"menu_items_inserted_record": menu_items_inserted_record},
    }
    return res


async def put_menu_items_id(
    request: Request,
    db: Session,
    raw_data: schemas.PutMenuItemsId,
):
    id: Union[int, float] = raw_data.id
    category_id: Union[int, float] = raw_data.category_id
    name: str = raw_data.name
    price: float = raw_data.price
    is_veg: Union[int, float] = raw_data.is_veg
    created_at_dt: str = convert_to_datetime(raw_data.created_at_dt)

    query = db.query(models.MenuItems)
    query = query.filter(and_(models.MenuItems.id == id))
    menu_items_edited_record = query.first()

    if menu_items_edited_record:
        for key, value in {
            "id": id,
            "name": name,
            "price": price,
            "is_veg": is_veg,
            "category_id": category_id,
            "created_at_dt": created_at_dt,
        }.items():
            setattr(menu_items_edited_record, key, value)

        db.commit()

        # db.refresh(menu_items_edited_record)

        menu_items_edited_record = (
            menu_items_edited_record.to_dict()
            if hasattr(menu_items_edited_record, "to_dict")
            else vars(menu_items_edited_record)
        )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"menu_items_edited_record": menu_items_edited_record},
    }
    return res


async def get_users(request: Request, db: Session):

    query = db.query(models.Users)

    users_all = query.all()
    users_all = (
        [new_data.to_dict() for new_data in users_all] if users_all else users_all
    )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"users_all": users_all},
    }
    return res


async def get_users_id(request: Request, db: Session, id: Union[int, float]):

    query = db.query(models.Users)
    query = query.filter(and_(models.Users.id == id))

    users_one = query.first()

    users_one = (
        (users_one.to_dict() if hasattr(users_one, "to_dict") else vars(users_one))
        if users_one
        else users_one
    )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"users_one": users_one},
    }
    return res


async def post_users(
    request: Request,
    db: Session,
    raw_data: schemas.PostUsers,
):
    email: str = raw_data.email
    password: str = raw_data.password
    created_at_dt: str = convert_to_datetime(raw_data.created_at_dt)

    record_to_be_added = {
        "email": email,
        "password": password,
        "created_at_dt": created_at_dt,
    }
    new_users = models.Users(**record_to_be_added)
    db.add(new_users)
    db.commit()
    # db.refresh(new_users)
    users_inserted_record = new_users.to_dict()

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"users_inserted_record": users_inserted_record},
    }
    return res


async def put_users_id(
    request: Request,
    db: Session,
    raw_data: schemas.PutUsersId,
):
    id: Union[int, float] = raw_data.id
    email: str = raw_data.email
    password: str = raw_data.password
    created_at_dt: str = convert_to_datetime(raw_data.created_at_dt)

    query = db.query(models.Users)
    query = query.filter(and_(models.Users.id == id))
    users_edited_record = query.first()

    if users_edited_record:
        for key, value in {
            "id": id,
            "email": email,
            "password": password,
            "created_at_dt": created_at_dt,
        }.items():
            setattr(users_edited_record, key, value)

        db.commit()

        # db.refresh(users_edited_record)

        users_edited_record = (
            users_edited_record.to_dict()
            if hasattr(users_edited_record, "to_dict")
            else vars(users_edited_record)
        )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"users_edited_record": users_edited_record},
    }
    return res


async def delete_users_id(request: Request, db: Session, id: Union[int, float]):

    query = db.query(models.Users)
    query = query.filter(and_(models.Users.id == id))

    record_to_delete = query.first()
    if record_to_delete:
        db.delete(record_to_delete)
        db.commit()
        users_deleted = record_to_delete.to_dict()
    else:
        users_deleted = record_to_delete

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"users_deleted": users_deleted},
    }
    return res


async def get_cart_items(request: Request, db: Session):

    query = db.query(models.CartItems)

    cart_items_all = query.all()
    cart_items_all = (
        [new_data.to_dict() for new_data in cart_items_all]
        if cart_items_all
        else cart_items_all
    )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"cart_items_all": cart_items_all},
    }
    return res


async def get_cart_items_id(request: Request, db: Session, id: Union[int, float]):

    query = db.query(models.CartItems)
    query = query.filter(and_(models.CartItems.id == id))

    cart_items_one = query.first()

    cart_items_one = (
        (
            cart_items_one.to_dict()
            if hasattr(cart_items_one, "to_dict")
            else vars(cart_items_one)
        )
        if cart_items_one
        else cart_items_one
    )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"cart_items_one": cart_items_one},
    }
    return res


async def post_cart_items(
    request: Request,
    db: Session,
    raw_data: schemas.PostCartItems,
):
    user_id: Union[int, float] = raw_data.user_id
    menu_item_id: Union[int, float] = raw_data.menu_item_id
    quantity: Union[int, float] = raw_data.quantity
    created_at_dt: str = convert_to_datetime(raw_data.created_at_dt)

    record_to_be_added = {
        "user_id": user_id,
        "quantity": quantity,
        "menu_item_id": menu_item_id,
        "created_at_dt": created_at_dt,
    }
    new_cart_items = models.CartItems(**record_to_be_added)
    db.add(new_cart_items)
    db.commit()
    # db.refresh(new_cart_items)
    cart_items_inserted_record = new_cart_items.to_dict()

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"cart_items_inserted_record": cart_items_inserted_record},
    }
    return res


async def put_cart_items_id(
    request: Request,
    db: Session,
    raw_data: schemas.PutCartItemsId,
):
    id: Union[int, float] = raw_data.id
    user_id: Union[int, float] = raw_data.user_id
    menu_item_id: Union[int, float] = raw_data.menu_item_id
    quantity: Union[int, float] = raw_data.quantity
    created_at_dt: str = convert_to_datetime(raw_data.created_at_dt)

    query = db.query(models.CartItems)
    query = query.filter(and_(models.CartItems.id == id))
    cart_items_edited_record = query.first()

    if cart_items_edited_record:
        for key, value in {
            "id": id,
            "user_id": user_id,
            "quantity": quantity,
            "menu_item_id": menu_item_id,
            "created_at_dt": created_at_dt,
        }.items():
            setattr(cart_items_edited_record, key, value)

        db.commit()

        # db.refresh(cart_items_edited_record)

        cart_items_edited_record = (
            cart_items_edited_record.to_dict()
            if hasattr(cart_items_edited_record, "to_dict")
            else vars(cart_items_edited_record)
        )

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"cart_items_edited_record": cart_items_edited_record},
    }
    return res


async def delete_menu_items_id(request: Request, db: Session, id: Union[int, float]):

    query = db.query(models.MenuItems)
    query = query.filter(and_(models.MenuItems.id == id))

    record_to_delete = query.first()
    if record_to_delete:
        db.delete(record_to_delete)
        db.commit()
        menu_items_deleted = record_to_delete.to_dict()
    else:
        menu_items_deleted = record_to_delete

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"menu_items_deleted": menu_items_deleted},
    }
    return res


async def delete_restaurants_id(request: Request, db: Session, id: Union[int, float]):

    query = db.query(models.Restaurants)
    query = query.filter(and_(models.Restaurants.id == id))

    record_to_delete = query.first()
    if record_to_delete:
        db.delete(record_to_delete)
        db.commit()
        restaurants_deleted = record_to_delete.to_dict()
    else:
        restaurants_deleted = record_to_delete

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"restaurants_deleted": restaurants_deleted},
    }
    return res


async def delete_cart_items_id(request: Request, db: Session, id: Union[int, float]):

    query = db.query(models.CartItems)
    query = query.filter(and_(models.CartItems.id == id))

    record_to_delete = query.first()
    if record_to_delete:
        db.delete(record_to_delete)
        db.commit()
        cart_items_deleted = record_to_delete.to_dict()
    else:
        cart_items_deleted = record_to_delete

    res = {
        "status": 200,
        "message": "This is the default message.",
        "data": {"cart_items_deleted": cart_items_deleted},
    }
    return res


async def post_platform_auth_package_mayson_auth_user_login(
    request: Request,
    db: Session,
    raw_data: schemas.PostPlatformAuthPackageMaysonAuthUserLogin,
):
    email: str = raw_data.email
    password: str = raw_data.password

    query = db.query(models.Users)
    query = query.filter(and_(models.Users.email == email))

    oneRecord = query.first()

    oneRecord = (
        (oneRecord.to_dict() if hasattr(oneRecord, "to_dict") else vars(oneRecord))
        if oneRecord
        else oneRecord
    )

    if oneRecord:
        from passlib.hash import md5_crypt

        password_hash = oneRecord["password"]
        password_valid = md5_crypt.verify(password, password_hash)
        if password_valid:
            validated_password = True
        else:
            validated_password = False
    else:
        validated_password = False

    login_status: str = "Login initiated"

    if validated_password:

        login_status = "Login success"

    else:

        raise HTTPException(status_code=401, detail="Bad credentials.")

    query = db.query(models.Users)
    query = query.filter(and_(models.Users.email == email))

    user_record = query.first()

    user_record = (
        (
            user_record.to_dict()
            if hasattr(user_record, "to_dict")
            else vars(user_record)
        )
        if user_record
        else user_record
    )

    import jwt
    from datetime import timezone

    secret_key = """Pdm2yOyzbJkxHtnY5I6ojdsf9nggsWMk88vDs4xDnzE="""
    bs_jwt_payload = {
        "exp": int(datetime.now(timezone.utc).timestamp() + 86400),
        "data": user_record,
    }

    generated_jwt = jwt.encode(bs_jwt_payload, secret_key, algorithm="HS256")

    login_status = "Login successful"

    res = {
        "status": 200,
        "message": "Login successful",
        "data": {"jwt": generated_jwt, "login_status": login_status},
    }
    return res


async def post_aiagent(
    request: Request,
    db: Session,
    raw_data: schemas.PostAiagent,
):
    systemprompt: str = raw_data.systemprompt
    userprompt: str = raw_data.userprompt

    client = get_provider_client(
        api_provider="openrouter",
        api_key=os.getenv("key_84215f8224934ddfb6d2917da0699bf2"),
    )
    print("client:", client)

    provider = MaysonAgentModelProvider(client)
    print("provider:", provider)

    run_config = RunConfig(
        model="""google/gemini-2.0-flash-001""",
        model_provider=provider,
        model_settings=ModelSettings(temperature=0.7),
    )
    print("run_config:", run_config)
    manager = AgentManager()
    AgentManager.configure(client)
    print("manager:", manager)
    myagent_agent = manager.get_or_create(
        dto=AgentBaseDto(
            agent_name="""myagent""",
            agent_description="",
            model_name="""google/gemini-2.0-flash-001""",
            system_prompt=systemprompt,
            temperature=0.7,
            input_guardrails=[],
            output_guardrails=[],
            tools=[],
        )
    )
    print("agent:", myagent_agent)

    try:
        agent = await asyncio.wait_for(
            run_agent_query(
                agent=myagent_agent, query=userprompt, run_config=run_config
            ),
            timeout=120,  # 2 minutes
        )
    except asyncio.TimeoutError:
        return {
            "status": 504,
            "message": "Agent timed out after 2 minutes.",
            "data": {"response": None},
        }
    print("return_variable_name", agent)

    res = {
        "status": 200,
        "message": "The request has been successfully processed",
        "data": {"agent": agent},
    }
    return res
