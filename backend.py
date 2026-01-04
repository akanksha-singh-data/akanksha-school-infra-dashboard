from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
from typing import Optional
import os
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

# Serve static files (place index.html inside ./static)

load_dotenv()

app = FastAPI(title="Bihar School Infrastructure Dashboard API")

app.mount("/static", StaticFiles(directory="static"), name="static")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DATABASE_URL = os.getenv("DATABASE_URL")
engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_recycle=300)

DISTRICT_MAPPING = {
    "West_Champaran_1_": "Pashchim Champaran",
    "East_Champaran": "Purbi Champaran",
    "Aurangabad": "Aurangabad",
    "Sheohar": "Sheohar",
    "Sitamarhi": "Sitamarhi",
    "Madhubani": "Madhubani",
    "Gopalganj": "Gopalganj",
    "Muzaffarpur": "Muzaffarpur",
    "Darbhanga": "Darbhanga",
    "Saharsa": "Saharsa",
    "Supaul": "Supaul",
    "Madhepura": "Madhepura",
    "Araria": "Araria",
    "Purnia": "Purnia",
    "Siwan": "Siwan",
    "Saran": "Saran",
    "Bhojpur": "Bhojpur",
    "Buxar": "Buxar",
    "Kaimur": "Kaimur (Bhabua)",
    "Rohtas": "Rohtas",
    "Jehanabad": "Jehanabad",
    "Arwal_1_": "Arwal",
    "Gaya": "Gaya",
    "Nawada": "Nawada",
    "Kishanganj": "Kishanganj",
    "Katihar": "Katihar",
    "Bhagalpur": "Bhagalpur",
    "Banka": "Banka",
    "Jamui": "Jamui",
    "Patna": "Patna",
    "Vaishali": "Vaishali",
    "Samastipur": "Samastipur",
    "Begusarai": "Begusarai",
    "Khagaria": "Khagaria",
    "Munger": "Munger",
    "Lakhisarai": "Lakhisarai",
    "Sheikhpura": "Sheikhpura",
    "Nalanda": "Nalanda",
}
DB_TO_SVG = {v: k for k, v in DISTRICT_MAPPING.items()}


def build_where_clause(districts=None, water=None, electricity=None, toilet=None,
                       library=None, ramp=None, handwash=None, kitchen=None):
    conditions = []
    params = {}

    if districts:
        district_list = [d.strip() for d in districts.split(",")]
        placeholders = ",".join([f":d{i}" for i in range(len(district_list))])
        conditions.append(f"district_name IN ({placeholders})")
        for i, d in enumerate(district_list):
            params[f"d{i}"] = d

    if water and water != "all":
        conditions.append("drinking_water_available = :water")
        params["water"] = water

    if electricity and electricity != "all":
        conditions.append("electricity_available = :electricity")
        params["electricity"] = electricity

    if toilet and toilet != "all":
        if toilet == "yes":
            conditions.append("school_toilet > 0")
        else:
            conditions.append("school_toilet = 0")

    if library and library != "all":
        if library == "yes":
            conditions.append("library_available = 1")
        else:
            conditions.append("library_available = 2")

    if ramp and ramp != "all":
        conditions.append("ramp_available = :ramp")
        params["ramp"] = ramp

    if handwash and handwash != "all":
        conditions.append("handwash_facility_near_toilet_urinal = :handwash")
        params["handwash"] = handwash

    if kitchen and kitchen != "all":
        conditions.append("kitchen_shed_available = :kitchen")
        params["kitchen"] = kitchen

    where = "WHERE " + " AND ".join(conditions) if conditions else ""
    return where, params

@app.get("/")
async def serve_frontend():
    index_path = os.path.join(os.path.dirname(__file__), "static", "index.html")
    return FileResponse(index_path)

@app.get("/api/svg/bihar")
async def get_bihar_svg():
    svg_path = os.path.join(os.path.dirname(__file__), "Bihar_districts.svg")
    return FileResponse(svg_path, media_type="image/svg+xml")



@app.get("/api/dashboard")
async def get_dashboard_data(
    districts: Optional[str] = None,
    water: Optional[str] = None,
    electricity: Optional[str] = None,
    toilet: Optional[str] = None,
    library: Optional[str] = None,
    ramp: Optional[str] = None,
    handwash: Optional[str] = None,
    kitchen: Optional[str] = None
):
    """Single optimized API for all dashboard data"""
    try:
        where, params = build_where_clause(districts, water, electricity, toilet, library, ramp, handwash, kitchen)

        with engine.connect() as conn:
            # Main stats query - all in one
            query = f"""
                SELECT
                    COUNT(*) as total_schools,
                    COUNT(DISTINCT district_name) as total_districts,
                    COUNT(DISTINCT block_name) as total_blocks,

                    -- Drinking Water
                    SUM(CASE WHEN drinking_water_available = 'Yes' THEN 1 ELSE 0 END) as water_yes,
                    SUM(CASE WHEN drinking_water_available = 'No' THEN 1 ELSE 0 END) as water_no,

                    -- Electricity
                    SUM(CASE WHEN electricity_available = 'Yes' THEN 1 ELSE 0 END) as electricity_yes,
                    SUM(CASE WHEN electricity_available = 'No' THEN 1 ELSE 0 END) as electricity_no,
                    SUM(CASE WHEN electricity_available = 'Yes , but not functional' THEN 1 ELSE 0 END) as electricity_nf,

                    -- Toilet
                    SUM(CASE WHEN school_toilet > 0 THEN 1 ELSE 0 END) as toilet_yes,
                    SUM(CASE WHEN school_toilet = 0 THEN 1 ELSE 0 END) as toilet_no,

                    -- Library
                    SUM(CASE WHEN library_available = 1 THEN 1 ELSE 0 END) as library_yes,
                    SUM(CASE WHEN library_available = 2 THEN 1 ELSE 0 END) as library_no,

                    -- Ramp
                    SUM(CASE WHEN ramp_available = 'Yes' THEN 1 ELSE 0 END) as ramp_yes,
                    SUM(CASE WHEN ramp_available = 'No' THEN 1 ELSE 0 END) as ramp_no,

                    -- Handwash
                    SUM(CASE WHEN handwash_facility_near_toilet_urinal = 'Yes' THEN 1 ELSE 0 END) as handwash_yes,
                    SUM(CASE WHEN handwash_facility_near_toilet_urinal = 'No' THEN 1 ELSE 0 END) as handwash_no,

                    -- Kitchen Shed
                    SUM(CASE WHEN kitchen_shed_available = 'Yes' THEN 1 ELSE 0 END) as kitchen_yes,
                    SUM(CASE WHEN kitchen_shed_available = 'No' THEN 1 ELSE 0 END) as kitchen_no,

                    -- Building Status
                    SUM(CASE WHEN building_status = 'Government Owned' THEN 1 ELSE 0 END) as building_govt,
                    SUM(CASE WHEN building_status = 'Government School in a Rent free building' THEN 1 ELSE 0 END) as building_rentfree,
                    SUM(CASE WHEN building_status = 'Rented' THEN 1 ELSE 0 END) as building_rented,
                    SUM(CASE WHEN building_status = 'School Running in other Department Building' THEN 1 ELSE 0 END) as building_other,
                    SUM(CASE WHEN building_status = 'No building (Running in Open Place)' THEN 1 ELSE 0 END) as building_none,

                    -- Boundary Wall
                    SUM(CASE WHEN boundarywall_type = 'Pucca' THEN 1 ELSE 0 END) as wall_pucca,
                    SUM(CASE WHEN boundarywall_type = 'Pucca but Broken' THEN 1 ELSE 0 END) as wall_broken,
                    SUM(CASE WHEN boundarywall_type = 'Partial' THEN 1 ELSE 0 END) as wall_partial,
                    SUM(CASE WHEN boundarywall_type = 'No boundary wall' THEN 1 ELSE 0 END) as wall_none,
                    SUM(CASE WHEN boundarywall_type IN ('Barbed wire fencing', 'Under Construction', 'Hedges', 'Others') THEN 1 ELSE 0 END) as wall_other,

                    -- Furniture
                    SUM(CASE WHEN furniture_available = 'Yes For All' THEN 1 ELSE 0 END) as furniture_full,
                    SUM(CASE WHEN furniture_available = 'Partially Available' THEN 1 ELSE 0 END) as furniture_partial,
                    SUM(CASE WHEN furniture_available = 'No Furniture available' THEN 1 ELSE 0 END) as furniture_none,

                    -- Numerical Sums
                    SUM(school_toilet) as total_toilets,
                    SUM(toilet_boys_total) as toilet_boys,
                    SUM(toilet_boys_functional) as toilet_boys_func,
                    SUM(toilet_girls_total) as toilet_girls,
                    SUM(toilet_girls_functional) as toilet_girls_func,
                    SUM(toilet_cwsn_boys_total) as toilet_cwsn_boys,
                    SUM(toilet_cwsn_girls_total) as toilet_cwsn_girls,
                    SUM(pucca_building) as pucca_rooms,
                    SUM(kuchcha_building) as kuchcha_rooms,
                    SUM(building_underconstruction) as rooms_underconstruction

                FROM infrastructure_facilities_district_wise
                {where}
            """

            result = conn.execute(text(query), params)
            r = result.fetchone()

            total = r[0] if r[0] else 0

            return {
                "summary": {
                    "total_schools": total,
                    "total_districts": r[1],
                    "total_blocks": r[2]
                },
                "categorical": {
                    "drinking_water": {"yes": r[3], "no": r[4]},
                    "electricity": {"yes": r[5], "no": r[6], "not_functional": r[7]},
                    "toilet": {"yes": r[8], "no": r[9]},
                    "library": {"yes": r[10], "no": r[11]},
                    "ramp": {"yes": r[12], "no": r[13]},
                    "handwash": {"yes": r[14], "no": r[15]},
                    "kitchen_shed": {"yes": r[16], "no": r[17]},
                    "building_status": {
                        "government": r[18],
                        "rent_free": r[19],
                        "rented": r[20],
                        "other_dept": r[21],
                        "no_building": r[22]
                    },
                    "boundary_wall": {
                        "pucca": r[23],
                        "broken": r[24],
                        "partial": r[25],
                        "none": r[26],
                        "other": r[27]
                    },
                    "furniture": {
                        "full": r[28],
                        "partial": r[29],
                        "none": r[30]
                    }
                },
                "numerical": {
                    "total_toilets": r[31],
                    "toilet_boys": r[32],
                    "toilet_boys_functional": r[33],
                    "toilet_girls": r[34],
                    "toilet_girls_functional": r[35],
                    "toilet_cwsn_boys": r[36],
                    "toilet_cwsn_girls": r[37],
                    "pucca_rooms": r[38],
                    "kuchcha_rooms": r[39],
                    "rooms_underconstruction": r[40]
                }
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/districts")
async def get_districts():
    """Get list of all districts"""
    try:
        with engine.connect() as conn:
            result = conn.execute(text("""
                SELECT district_name, COUNT(*) as schools, COUNT(DISTINCT block_name) as blocks
                FROM infrastructure_facilities_district_wise
                GROUP BY district_name
                ORDER BY district_name
            """))
            return {"districts": [{"name": r[0], "schools": r[1], "blocks": r[2]} for r in result.fetchall()]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/district-stats")
async def get_district_stats():
    """Get stats for heatmap - all metrics"""
    try:
        with engine.connect() as conn:
            result = conn.execute(text("""
                SELECT
                    district_name,
                    COUNT(*) as total,

                    -- Categorical (Yes counts)
                    SUM(CASE WHEN drinking_water_available = 'Yes' THEN 1 ELSE 0 END) as water_yes,
                    SUM(CASE WHEN drinking_water_available = 'No' THEN 1 ELSE 0 END) as water_no,
                    SUM(CASE WHEN electricity_available = 'Yes' THEN 1 ELSE 0 END) as electricity_yes,
                    SUM(CASE WHEN electricity_available = 'No' THEN 1 ELSE 0 END) as electricity_no,
                    SUM(CASE WHEN electricity_available = 'Yes , but not functional' THEN 1 ELSE 0 END) as electricity_nf,
                    SUM(CASE WHEN school_toilet > 0 THEN 1 ELSE 0 END) as toilet_available,
                    SUM(CASE WHEN school_toilet = 0 THEN 1 ELSE 0 END) as toilet_not_available,
                    SUM(CASE WHEN library_available = 1 THEN 1 ELSE 0 END) as library_yes,
                    SUM(CASE WHEN library_available = 2 THEN 1 ELSE 0 END) as library_no,
                    SUM(CASE WHEN ramp_available = 'Yes' THEN 1 ELSE 0 END) as ramp_yes,
                    SUM(CASE WHEN ramp_available = 'No' THEN 1 ELSE 0 END) as ramp_no,
                    SUM(CASE WHEN handwash_facility_near_toilet_urinal = 'Yes' THEN 1 ELSE 0 END) as handwash_yes,
                    SUM(CASE WHEN handwash_facility_near_toilet_urinal = 'No' THEN 1 ELSE 0 END) as handwash_no,
                    SUM(CASE WHEN kitchen_shed_available = 'Yes' THEN 1 ELSE 0 END) as kitchen_yes,
                    SUM(CASE WHEN kitchen_shed_available = 'No' THEN 1 ELSE 0 END) as kitchen_no,

                    -- Building Status
                    SUM(CASE WHEN building_status = 'Government Owned' THEN 1 ELSE 0 END) as building_govt,
                    SUM(CASE WHEN building_status = 'Government School in a Rent free building' THEN 1 ELSE 0 END) as building_rentfree,
                    SUM(CASE WHEN building_status = 'Rented' THEN 1 ELSE 0 END) as building_rented,
                    SUM(CASE WHEN building_status = 'No building (Running in Open Place)' THEN 1 ELSE 0 END) as building_none,

                    -- Boundary Wall
                    SUM(CASE WHEN boundarywall_type = 'Pucca' THEN 1 ELSE 0 END) as wall_pucca,
                    SUM(CASE WHEN boundarywall_type = 'Pucca but Broken' THEN 1 ELSE 0 END) as wall_broken,
                    SUM(CASE WHEN boundarywall_type = 'Partial' THEN 1 ELSE 0 END) as wall_partial,
                    SUM(CASE WHEN boundarywall_type = 'No boundary wall' THEN 1 ELSE 0 END) as wall_none,

                    -- Furniture
                    SUM(CASE WHEN furniture_available = 'Yes For All' THEN 1 ELSE 0 END) as furniture_full,
                    SUM(CASE WHEN furniture_available = 'Partially Available' THEN 1 ELSE 0 END) as furniture_partial,
                    SUM(CASE WHEN furniture_available = 'No Furniture available' THEN 1 ELSE 0 END) as furniture_none,

                    -- Numerical sums
                    SUM(school_toilet) as total_toilets,
                    SUM(toilet_boys_total) as toilet_boys,
                    SUM(toilet_boys_functional) as toilet_boys_func,
                    SUM(toilet_girls_total) as toilet_girls,
                    SUM(toilet_girls_functional) as toilet_girls_func,
                    SUM(toilet_cwsn_boys_total) as cwsn_boys,
                    SUM(toilet_cwsn_boys_functional) as cwsn_boys_func,
                    SUM(toilet_cwsn_girls_total) as cwsn_girls,
                    SUM(toilet_cwsn_girls_functional) as cwsn_girls_func,
                    SUM(number_of_computer_Labs) as computer_labs,
                    SUM(pucca_building) as pucca_rooms,
                    SUM(kuchcha_building) as kuchcha_rooms,
                    SUM(tent_school) as tent_schools,
                    SUM(building_underconstruction) as under_construction

                FROM infrastructure_facilities_district_wise
                GROUP BY district_name
            """))

            stats = []
            for r in result.fetchall():
                stats.append({
                    "name": r[0],
                    "svg_id": DB_TO_SVG.get(r[0], ""),
                    "total": r[1],
                    # Categorical
                    "water_yes": r[2], "water_no": r[3],
                    "electricity_yes": r[4], "electricity_no": r[5], "electricity_nf": r[6],
                    "toilet_available": r[7], "toilet_not_available": r[8],
                    "library_yes": r[9], "library_no": r[10],
                    "ramp_yes": r[11], "ramp_no": r[12],
                    "handwash_yes": r[13], "handwash_no": r[14],
                    "kitchen_yes": r[15], "kitchen_no": r[16],
                    # Building
                    "building_govt": r[17], "building_rentfree": r[18],
                    "building_rented": r[19], "building_none": r[20],
                    # Wall
                    "wall_pucca": r[21], "wall_broken": r[22],
                    "wall_partial": r[23], "wall_none": r[24],
                    # Furniture
                    "furniture_full": r[25], "furniture_partial": r[26], "furniture_none": r[27],
                    # Numerical
                    "total_toilets": r[28], "toilet_boys": r[29], "toilet_boys_func": r[30],
                    "toilet_girls": r[31], "toilet_girls_func": r[32],
                    "cwsn_boys": r[33], "cwsn_boys_func": r[34],
                    "cwsn_girls": r[35], "cwsn_girls_func": r[36],
                    "computer_labs": r[37], "pucca_rooms": r[38], "kuchcha_rooms": r[39],
                    "tent_schools": r[40], "under_construction": r[41]
                })
            return {"stats": stats, "mapping": DISTRICT_MAPPING}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/blocks/{district}")
async def get_block_stats(district: str):
    """Get block-wise stats for a district - all metrics"""
    try:
        with engine.connect() as conn:
            result = conn.execute(text("""
                SELECT
                    block_name,
                    COUNT(*) as total,

                    -- Basic Facilities
                    SUM(CASE WHEN drinking_water_available = 'Yes' THEN 1 ELSE 0 END) as water_yes,
                    SUM(CASE WHEN drinking_water_available = 'No' THEN 1 ELSE 0 END) as water_no,
                    SUM(CASE WHEN electricity_available = 'Yes' THEN 1 ELSE 0 END) as elec_yes,
                    SUM(CASE WHEN electricity_available = 'No' THEN 1 ELSE 0 END) as elec_no,
                    SUM(CASE WHEN electricity_available = 'Yes , but not functional' THEN 1 ELSE 0 END) as elec_nf,
                    SUM(CASE WHEN school_toilet > 0 THEN 1 ELSE 0 END) as toilet_yes,
                    SUM(CASE WHEN school_toilet = 0 THEN 1 ELSE 0 END) as toilet_no,
                    SUM(CASE WHEN library_available = 1 THEN 1 ELSE 0 END) as lib_yes,
                    SUM(CASE WHEN library_available = 2 THEN 1 ELSE 0 END) as lib_no,
                    SUM(CASE WHEN ramp_available = 'Yes' THEN 1 ELSE 0 END) as ramp_yes,
                    SUM(CASE WHEN ramp_available = 'No' THEN 1 ELSE 0 END) as ramp_no,
                    SUM(CASE WHEN handwash_facility_near_toilet_urinal = 'Yes' THEN 1 ELSE 0 END) as handwash_yes,
                    SUM(CASE WHEN handwash_facility_near_toilet_urinal = 'No' THEN 1 ELSE 0 END) as handwash_no,
                    SUM(CASE WHEN kitchen_shed_available = 'Yes' THEN 1 ELSE 0 END) as kitchen_yes,
                    SUM(CASE WHEN kitchen_shed_available = 'No' THEN 1 ELSE 0 END) as kitchen_no,

                    -- Building Status
                    SUM(CASE WHEN building_status = 'Government Owned' THEN 1 ELSE 0 END) as building_govt,
                    SUM(CASE WHEN building_status = 'Government School in a Rent free building' THEN 1 ELSE 0 END) as building_rentfree,
                    SUM(CASE WHEN building_status = 'Rented' THEN 1 ELSE 0 END) as building_rented,
                    SUM(CASE WHEN building_status = 'No building (Running in Open Place)' THEN 1 ELSE 0 END) as building_none,

                    -- Boundary Wall
                    SUM(CASE WHEN boundarywall_type = 'Pucca' THEN 1 ELSE 0 END) as wall_pucca,
                    SUM(CASE WHEN boundarywall_type = 'Pucca but Broken' THEN 1 ELSE 0 END) as wall_broken,
                    SUM(CASE WHEN boundarywall_type = 'Partial' THEN 1 ELSE 0 END) as wall_partial,
                    SUM(CASE WHEN boundarywall_type = 'No boundary wall' THEN 1 ELSE 0 END) as wall_none,

                    -- Furniture
                    SUM(CASE WHEN furniture_available = 'Yes For All' THEN 1 ELSE 0 END) as furniture_full,
                    SUM(CASE WHEN furniture_available = 'Partially Available' THEN 1 ELSE 0 END) as furniture_partial,
                    SUM(CASE WHEN furniture_available = 'No Furniture available' THEN 1 ELSE 0 END) as furniture_none,

                    -- Toilet Infrastructure
                    SUM(school_toilet) as total_toilets,
                    SUM(toilet_boys_total) as toilet_boys,
                    SUM(toilet_boys_functional) as toilet_boys_func,
                    SUM(toilet_girls_total) as toilet_girls,
                    SUM(toilet_girls_functional) as toilet_girls_func,

                    -- CWSN Toilets
                    SUM(toilet_cwsn_boys_total) as cwsn_boys,
                    SUM(toilet_cwsn_boys_functional) as cwsn_boys_func,
                    SUM(toilet_cwsn_girls_total) as cwsn_girls,
                    SUM(toilet_cwsn_girls_functional) as cwsn_girls_func,

                    -- Building Rooms
                    SUM(pucca_building) as pucca_rooms,
                    SUM(kuchcha_building) as kuchcha_rooms,
                    SUM(building_underconstruction) as under_construction,
                    SUM(tent_school) as tent_schools,

                    -- Other
                    SUM(number_of_computer_Labs) as computer_labs

                FROM infrastructure_facilities_district_wise
                WHERE district_name = :district
                GROUP BY block_name
                ORDER BY block_name
            """), {"district": district})

            blocks = []
            for r in result.fetchall():
                blocks.append({
                    "name": r[0], "total": r[1],
                    # Basic Facilities
                    "water": {"yes": r[2], "no": r[3]},
                    "electricity": {"yes": r[4], "no": r[5], "nf": r[6]},
                    "toilet": {"yes": r[7], "no": r[8]},
                    "library": {"yes": r[9], "no": r[10]},
                    "ramp": {"yes": r[11], "no": r[12]},
                    "handwash": {"yes": r[13], "no": r[14]},
                    "kitchen": {"yes": r[15], "no": r[16]},
                    # Building Status
                    "building": {"govt": r[17], "rentfree": r[18], "rented": r[19], "none": r[20]},
                    # Boundary Wall
                    "wall": {"pucca": r[21], "broken": r[22], "partial": r[23], "none": r[24]},
                    # Furniture
                    "furniture": {"full": r[25], "partial": r[26], "none": r[27]},
                    # Toilet Infrastructure
                    "toilet_infra": {"total": r[28], "boys": r[29], "boys_func": r[30], "girls": r[31], "girls_func": r[32]},
                    # CWSN
                    "cwsn": {"boys": r[33], "boys_func": r[34], "girls": r[35], "girls_func": r[36]},
                    # Building Rooms
                    "rooms": {"pucca": r[37], "kuchcha": r[38], "under_construction": r[39], "tent": r[40]},
                    # Other
                    "computer_labs": r[41]
                })
            return {"district": district, "blocks": blocks}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))




if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
