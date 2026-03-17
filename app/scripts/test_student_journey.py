import httpx
import asyncio
import json
import pytest

BASE_URL = "http://localhost:8890/api/v1"

@pytest.mark.asyncio
async def test_journey():
    async with httpx.AsyncClient() as client:
        print("--- Start Student Journey Test ---")
        
        # 1. Login
        print("1. Logging in as student...")
        login_res = await client.post(f"{BASE_URL}/auth/login", json={
            "email": "student@test.com",
            "password": "password123"
        })
        if login_res.status_code != 200:
            print(f"❌ Login failed: {login_res.text}")
            return
        
        token = login_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        print("✅ Login successful")
        
        # 2. Check initial balance
        balance_res = await client.get(f"{BASE_URL}/wallet/balance", headers=headers)
        initial_balance = balance_res.json()["balance"]
        print(f"Initial Balance: {initial_balance} EGP")
        
        # 3. Redeem Scratch Card
        print("2. Redeeming Scratch Card 'SEED-1234-5678'...")
        redeem_res = await client.post(f"{BASE_URL}/wallet/redeem-card", 
            json={"code": "SEED-1234-5678"},
            headers=headers
        )
        if redeem_res.status_code != 200:
            print(f"❌ Redemption failed: {redeem_res.text}")
            return
        
        new_balance = redeem_res.json()["new_balance"]
        print(f"✅ Card redeemed. New Balance: {new_balance} EGP")
        
        # 4. Purchase Bundle
        print("3. Purchasing Bundle ID 1 (Price 80)...")
        purchase_res = await client.post(f"{BASE_URL}/bundles/1/purchase", headers=headers)
        if purchase_res.status_code != 200:
            print(f"❌ Purchase failed: {purchase_res.text}")
            return
        
        final_balance = purchase_res.json()["remaining_balance"]
        print(f"✅ Bundle purchased. Final Balance: {final_balance} EGP")
        
        # 5. Access Lesson 1 (Initial Check)
        print("4. Accessing Lesson 1 (Access Check)...")
        access_res = await client.get(f"{BASE_URL}/lessons/1/access", headers=headers)
        if access_res.status_code != 200:
            print(f"❌ Access failed: {access_res.text}")
            return
        
        initial_watches = access_res.json()["remaining_watches"]
        print(f"Remaining Watches: {initial_watches}")
        
        # 6. Start Watch Lesson 1
        print("5. Starting Watch (Trigger Decrement)...")
        watch_res = await client.post(f"{BASE_URL}/lessons/1/start-watch", headers=headers)
        if watch_res.status_code != 200:
            print(f"❌ Watch trigger failed: {watch_res.text}")
            return
        
        print(f"✅ Watch triggered. Status: {watch_res.json()['message']}")
        
        # 7. Final Verification
        print("6. Final verification of remaining watches...")
        verify_res = await client.get(f"{BASE_URL}/lessons/1/access", headers=headers)
        final_watches = verify_res.json()["remaining_watches"]
        print(f"Final Remaining Watches: {final_watches}")
        
        if final_watches < initial_watches:
            print("\n🎊 TEST SUCCESSFUL: Student journey completed end-to-end!")
        else:
            print("\n⚠️ TEST FAILED: Watch count did not decrement.")

if __name__ == "__main__":
    asyncio.run(test_journey())
