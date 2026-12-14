"""/me — the signed-in customer's profile, addresses, wishlist and security settings (FR-027)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from clients.db_client import UnitOfWork, get_uow
from utils.security_util import CustomerContext, get_customer
from modules.user.user_service import AccountService
from modules.auth.auth_otp_service import challenge_view
from modules.auth.auth_service import CustomerAuthService, customer_view
from utils.route_util import TypedRoute
from modules.user.user_dto import CreateAddressOut, EmailChangeOut, GetMeOut, GetWishlistOut, ListAddressesOut, MergeWishlistOut, UpdateAddressOut, UpdateMeOut
from modules.user.user_dto import AddressIn, AddressPatch, EmailChangeIn, ProfileUpdate, WishlistMergeIn

router = APIRouter(route_class=TypedRoute, prefix="/me")


def _json(data: Any, status: int = 200) -> JSONResponse:
    resp = JSONResponse(jsonable_encoder(data, by_alias=True), status_code=status)
    resp.headers["Cache-Control"] = "no-store"
    return resp


@router.get("", tags=["Account"], summary="My profile", response_model=GetMeOut)
def get_me(uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    return _json(customer_view(AccountService(uow.session, me.id).customer()))


@router.patch("", tags=["Account"], summary="Edit profile (saves immediately)", response_model=UpdateMeOut)
def update_me(dto: ProfileUpdate, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    return _json(AccountService(uow.session, me.id).update_profile(dto.model_dump(exclude_unset=True)))


@router.post("/email/change", tags=["Account"], status_code=202, summary="Start an email change: OTP is sent to the NEW address", response_model=EmailChangeOut)
def email_change(dto: EmailChangeIn, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    ch = CustomerAuthService(uow).start_email_change(me.id, dto.new_email, dto.password)
    return _json({"challenge": challenge_view(ch)}, 202)  # confirm with POST /auth/otp/verify


@router.get("/addresses", tags=["Account"], response_model=ListAddressesOut)
def list_addresses(uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    return _json({"data": AccountService(uow.session, me.id).list_addresses()})


@router.post("/addresses", tags=["Account"], status_code=201, response_model=CreateAddressOut)
def create_address(dto: AddressIn, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    return _json(AccountService(uow.session, me.id).create_address(dto.model_dump()), 201)


@router.patch("/addresses/{address_id}", tags=["Account"], response_model=UpdateAddressOut)
def update_address(address_id: str, dto: AddressPatch, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    return _json(AccountService(uow.session, me.id).update_address(address_id, dto.model_dump(exclude_unset=True)))


@router.delete("/addresses/{address_id}", tags=["Account"], status_code=204)
def delete_address(address_id: str, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    AccountService(uow.session, me.id).delete_address(address_id)
    return Response(status_code=204)


@router.get("/wishlist", tags=["Account"], response_model=GetWishlistOut)
def get_wishlist(uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    return _json(AccountService(uow.session, me.id).wishlist())


@router.post("/wishlist/merge", tags=["Account"], summary="Merge a guest wishlist after sign-in", response_model=MergeWishlistOut)
def merge_wishlist(dto: WishlistMergeIn, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    svc = AccountService(uow.session, me.id)
    svc.merge_wishlist(dto.product_ids)
    uow.session.flush()
    return _json(svc.wishlist())


@router.put("/wishlist/{product_id}", tags=["Account"], status_code=204)
def add_wishlist(product_id: str, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    AccountService(uow.session, me.id).add_to_wishlist(product_id)
    return Response(status_code=204)


@router.delete("/wishlist/{product_id}", tags=["Account"], status_code=204)
def remove_wishlist(product_id: str, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    AccountService(uow.session, me.id).remove_from_wishlist(product_id)
    return Response(status_code=204)
