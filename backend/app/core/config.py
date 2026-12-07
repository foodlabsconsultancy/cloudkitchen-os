import os
class Settings:
    DATABASE_URL=os.getenv("DATABASE_URL","postgresql://ck:ckpass@localhost:5432/cloudkitchen")
    REDIS_URL=os.getenv("REDIS_URL","redis://localhost:6379")
    OLLAMA_HOST=os.getenv("OLLAMA_HOST","http://localhost:11434")
    SWIGGY_SECRET=os.getenv("SWIGGY_SECRET","swiggy_test_secret")
    ZOMATO_SECRET=os.getenv("ZOMATO_SECRET","zomato_test_secret")
    RAZORPAY_SECRET=os.getenv("RAZORPAY_SECRET","rzp_test_secret")
settings=Settings()
