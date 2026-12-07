from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.schemas import InventoryItemIn, InventoryItemOut, RecipeIn, RecipeOut
from app.db.models import InventoryItem, Recipe
from app.db.session import get_db
from app.deps import CurrentUser, get_current_user, require_roles

router = APIRouter()


@router.get("/", response_model=list[InventoryItemOut])
def list_inventory(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    q = select(InventoryItem).where(InventoryItem.tenant_id == user.tenant_id)
    return db.scalars(q.order_by(InventoryItem.sku)).all()


@router.put("/items", response_model=InventoryItemOut)
def upsert_item(
    body: InventoryItemIn,
    user: CurrentUser = Depends(require_roles("owner", "manager")),
    db: Session = Depends(get_db),
):
    item = db.scalar(
        select(InventoryItem).where(
            InventoryItem.tenant_id == user.tenant_id, InventoryItem.sku == body.sku
        )
    )
    if item is None:
        item = InventoryItem(tenant_id=user.tenant_id, **body.model_dump())
        db.add(item)
    else:
        for key, value in body.model_dump().items():
            setattr(item, key, value)
    db.commit()
    return item


@router.get("/low-stock", response_model=list[InventoryItemOut])
def low_stock(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    q = select(InventoryItem).where(
        InventoryItem.tenant_id == user.tenant_id,
        InventoryItem.stock <= InventoryItem.reorder_level,
    )
    return db.scalars(q.order_by(InventoryItem.sku)).all()


@router.get("/recipes", response_model=list[RecipeOut])
def list_recipes(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    q = select(Recipe).where(Recipe.tenant_id == user.tenant_id)
    return db.scalars(q.order_by(Recipe.dish)).all()


@router.put("/recipes", response_model=RecipeOut)
def upsert_recipe(
    body: RecipeIn,
    user: CurrentUser = Depends(require_roles("owner", "manager")),
    db: Session = Depends(get_db),
):
    ingredients = [i.model_dump() for i in body.ingredients]
    recipe = db.scalar(
        select(Recipe).where(Recipe.tenant_id == user.tenant_id, Recipe.dish == body.dish)
    )
    if recipe is None:
        recipe = Recipe(tenant_id=user.tenant_id, dish=body.dish, ingredients=ingredients)
        db.add(recipe)
    else:
        recipe.ingredients = ingredients
    db.commit()
    return recipe


class ConsumeIn(BaseModel):
    dish: str
    qty: int = Field(default=1, gt=0)


@router.post("/consume", response_model=list[InventoryItemOut])
def consume(
    body: ConsumeIn,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Deduct a dish's ingredients from stock. Refuses if any ingredient would go negative."""
    recipe = db.scalar(
        select(Recipe).where(Recipe.tenant_id == user.tenant_id, Recipe.dish == body.dish)
    )
    if recipe is None:
        raise HTTPException(404, "No recipe for this dish")
    skus = [i["sku"] for i in recipe.ingredients]
    items = {
        i.sku: i
        for i in db.scalars(
            select(InventoryItem)
            .where(InventoryItem.tenant_id == user.tenant_id, InventoryItem.sku.in_(skus))
            .with_for_update()
        )
    }
    for ing in recipe.ingredients:
        item = items.get(ing["sku"])
        need = Decimal(str(ing["qty"])) * body.qty
        if item is None:
            raise HTTPException(409, f"Ingredient {ing['sku']} is not in inventory")
        if item.stock < need:
            raise HTTPException(409, f"Not enough {item.name}: need {need}, have {item.stock}")
        item.stock -= need
    db.commit()
    return list(items.values())
