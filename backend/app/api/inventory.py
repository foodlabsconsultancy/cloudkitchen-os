
from fastapi import APIRouter
router = APIRouter()
inventory = [
    {"sku":"CHK-BRST-1KG","name":"Chicken Breast","stock": 12.5,"unit":"kg","reorder":5,"cost_per_unit":220},
    {"sku":"PNR-1KG","name":"Paneer","stock": 3.2,"unit":"kg","reorder":5,"cost_per_unit":380},
    {"sku":"RICE-BAS-5KG","name":"Basmati Rice","stock": 18,"unit":"kg","reorder":10,"cost_per_unit":95},
]
recipes = [
    {"dish":"Biryani","ingredients":[{"sku":"CHK-BRST-1KG","qty":0.25},{"sku":"RICE-BAS-5KG","qty":0.2}],"cogs": 74},
]

@router.get("/")
def list_inventory(): return inventory

@router.get("/low-stock")
def low_stock(): return [i for i in inventory if i["stock"]<=i["reorder"]]

@router.get("/recipes")
def list_recipes(): return recipes

@router.post("/consume")
def consume(dish: str, qty: int=1):
    # FIFO consumption simulation
    for r in recipes:
        if r["dish"]==dish:
            for ing in r["ingredients"]:
                for item in inventory:
                    if item["sku"]==ing["sku"]:
                        item["stock"]-= ing["qty"]*qty
    return {"status":"consumed","inventory":inventory}
