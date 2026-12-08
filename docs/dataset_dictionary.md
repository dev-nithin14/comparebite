# CompareBite – Dataset Dictionary & Capability Assessment

**Source:** `https://huggingface.co/datasets/ManikaSaini/zomato-restaurant-recommendation`  
**Available Files:** `.gitattributes`, `zomato.csv`  
**Records:** `51,717`  
**Columns:** `17`  
**Exact Duplicate Rows:** `0` *(Note: the same restaurant can appear across multiple `listed_in(type)` or `listed_in(city)` listings and is deduplicated during cleaning.)*

## 0. Supplemental Mysuru Place Listings

The runtime catalog adds 60 community-mapped place records (20 restaurants, 20 cafes, and 20 fast-food places) from OpenStreetMap search results retrieved on 2026-12-09. The snapshot is stored separately at `data/supplemental/mysuru_openstreetmap.csv`; it does not add ratings or reviews to the Bengaluru review dataset.

Each record retains its OpenStreetMap node/way ID and source URL. Names, category, locality, and available road/suburb fields come from the map response. Cuisine, ratings, votes, prices, online ordering, and table booking are left unknown when not supplied. `rest_type` is a display mapping of the OSM amenity type (`restaurant`, `cafe`, or `fast_food`). Listing status and current business availability are not verified.

The derived supplement is subject to the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Attribute the data to [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright); attribution is shown in the site footer and per-record links are available in discovery results.

---

## 1. Schema, Data Types & Missing Values

| # | Column Name | Data Type | Missing Values | Description |
|---|---|---|---|---|
| 1 | `url` | `str` | 0 | Zomato restaurant page URL |
| 2 | `address` | `str` | 0 | Full street address |
| 3 | `name` | `str` | 0 | Restaurant name |
| 4 | `online_order` | `str` | 0 | Online ordering availability (`Yes` / `No`) |
| 5 | `book_table` | `str` | 0 | Table booking availability (`Yes` / `No`) |
| 6 | `rate` | `str` | 7,775 | Overall rating string (e.g., `4.1/5`, `NEW`, `-`) |
| 7 | `votes` | `int64` | 0 | Total number of user votes |
| 8 | `phone` | `str` | 1,208 | Contact phone number(s) |
| 9 | `location` | `str` | 21 | Neighbourhood / locality name |
| 10 | `rest_type` | `str` | 227 | Restaurant type (e.g., `Casual Dining`, `Cafe`) |
| 11 | `dish_liked` | `str` | 28,078 | Comma-separated popular dishes |
| 12 | `cuisines` | `str` | 45 | Comma-separated cuisines served |
| 13 | `approx_cost(for two people)` | `str` | 346 | Approximate cost for two (string, may contain commas) |
| 14 | `reviews_list` | `str` | 0 | Stringified list of `(rating, review_text)` tuples |
| 15 | `menu_item` | `str` | 0 | Stringified list of menu items (often `[]`) |
| 16 | `listed_in(type)` | `str` | 0 | Listing category (e.g., `Delivery`, `Dine-out`, `Buffet`) |
| 17 | `listed_in(city)` | `str` | 0 | City/area listing |

---

## 2. Field Groupings

- **Restaurant Fields:** `url`, `name`, `online_order`, `book_table`, `rate`, `votes`, `phone`, `rest_type`, `cuisines`, `approx_cost(for two people)`, `listed_in(type)`
- **Review Fields:** `reviews_list`
- **Location Fields:** `address`, `location`, `listed_in(city)`
- **Food-Item / Dish Fields:** `dish_liked`, `menu_item` *(plus dish mentions inside `reviews_list`)*

---

## 3. Sample Records

1. **Jalsa** — `Banashankari` | Rating: `4.1/5` | Votes: `775` | Cuisines: `North Indian, Mughlai, Chinese` | Type: `Casual Dining` | Cost for two: `800`
2. **Spice Elephant** — `Banashankari` | Rating: `4.1/5` | Votes: `787` | Cuisines: `Chinese, North Indian, Thai` | Type: `Casual Dining` | Cost for two: `800`
3. **San Churro Cafe** — `Banashankari` | Rating: `3.8/5` | Votes: `918` | Cuisines: `Cafe, Mexican, Italian` | Type: `Cafe, Casual Dining` | Cost for two: `800`

---

## 4. Supported vs. Unsupported Capabilities

| Capability | Status | Notes |
|---|---|---|
| **Restaurant discovery** | **Supported** | Supported via `name`, `rest_type`, `rate`, `votes`, `approx_cost(for two people)`, `listed_in(type)`. |
| **Cuisine filtering** | **Supported** | Supported via `cuisines` (comma-separated values). |
| **Vegetarian / non-vegetarian classification** | **Not directly supported** | No dedicated veg/non-veg column exists. Only indirect/partial signals may appear in `cuisines`, `dish_liked`, or `reviews_list`. |
| **Locality-based matching** | **Supported** | Supported via `location`, `listed_in(city)`, and `address`. |
| **Distance-based matching** | **Not supported** | No latitude/longitude coordinates exist in the dataset. |
| **Review analysis** | **Supported** | Supported via `reviews_list` (though some entries may be empty `[]`). |
| **Food-item ranking** | **Supported** | Supported via `dish_liked` (28,078 missing), `menu_item`, and dish mentions extracted from `reviews_list`. |
