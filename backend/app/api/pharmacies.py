from fastapi import APIRouter


router = APIRouter(tags=["pharmacies"])


@router.get("/api/pharmacies")
def pharmacies():
    return [
        {
            "id": "rx-gurgaon-01",
            "name": "Apollo Pharmacy",
            "city": "Gurugram",
            "credential": "Chain pharmacy listing; verify locally",
            "verified": False,
        },
        {
            "id": "rx-mumbai-01",
            "name": "MedPlus",
            "city": "Mumbai",
            "credential": "Chain pharmacy listing; verify locally",
            "verified": False,
        },
    ]
