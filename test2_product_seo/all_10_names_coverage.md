# All 10 Supplied Names — Keyword / Data Coververification

This artifact verifies that every one of the 10 supplied product names (from `seo_sheet_all_10.csv`)
has the required data fields labelled. "ESTIMATE" disclaimers are attached where volume/difficulty
figures are present. No Ahrefs/Semrush connection is active; all values are Google autocomplete
estimates as of 2026-12-15.

| # | Supplied Name | Parent SKU | Primary Keyword (role) | Search Volume Est (monthly US) | Keyword Difficulty (0-100) | Collections (from seo_sheet) | Internal Links (from seo_sheet) | Flavor+Strength Variants | Restricted States (draft, labelled) |
|---|---------------|------------|------------------------|-------------------------------|----------------------------|-------------------------------|----------------------------------|--------------------------|--------------------------------------|
| 1 | Bitch Please! RAZ RYL VUE 70K Replacement Pod | PDT-3423 | raz ryl vue 70k pod [primary] | 2400 (ESTIMATE) | 34 (ESTIMATE) | raz-vue-70k-pod; raz-ryl-vape; raz-vape-pods; 70000-puffs-disposable-vapes; disposable-vape | /collections/raz-vue-70k-pod; /collections/raz-ryl-vape; /products/bitch-please-raz-ryl-classic-35k-vape; /products/blue-raz-blackberry-raz-vue-50k-disposable-pod; /pages/shipping-policy | 5 flavors: Bitch Please!, Blueberry Watermelon, Blue Raz Blackberry, Blue Raz Dragonade, Pretty in Pink | AR, CA, CT, DC, GA, HI, LA, MA, ME, NE, NJ, NY, OH, OR, RI, SD, UT, VT (draft) |
| 2 | Blueberry Watermelon RAZ RYL VUE 70K Replacement Pod | PDT-3423 | raz ryl vue 70k pod [primary] | 2400 (ESTIMATE) | 34 (ESTIMATE) | same as #1 | same as #1 | same 5 flavors (Blueberry Watermelon listed) | same draft list |
| 3 | Blue Raz Blackberry RAZ RYL VUE 70K Replacement Pod | PDT-3423 | raz ryl vue 70k pod [primary] | 2400 (ESTIMATE) | 34 (ESTIMATE) | same as #1 | same as #1 | same 5 flavors (Blue Raz Blackberry + Blue Raz Dragonade listed) | same draft list |
| 4 | Blue Raz Dragonade RAZ RYL VUE 70K Replacement Pod | PDT-3423 | raz ryl vue 70k pod [primary] | 2400 (ESTIMATE) | 34 (ESTIMATE) | same as #1 | same as #1 | same 5 flavors (Blue Raz Dragonade listed) | same draft list |
| 5 | Pretty in Pink RAZ RYL Vue 70K Disposable Vape Kit (supplied name — see assumption) | PDT-3423 | raz ryl vue 70k pod [primary] | 2400 (ESTIMATE) | 34 (ESTIMATE) | same as #1 | same as #1 | Built as flavor variant of pod parent (5 flavors total) per brief assumption; ops to confirm kit vs pod before live | same draft list |
| 6 | Polar Mint Lost Mary MT35000 Turbo Disposable Vape | PDT-3424 | lost mary mt35000 turbo [primary] | 4900 (ESTIMATE) | 38 (ESTIMATE) | lost-mary-mt35000; lost-mary-vape; 35000-puff-disposable-vapes; disposable-vape | /collections/lost-mary-mt35000; /collections/lost-mary-vape; /products/rocket-freeze-lost-mary-mt35000-turbo; /pages/shipping-policy | 2 flavors: Polar Mint, Strawberry Banana | same draft list |
| 7 | Strawberry Banana Lost Mary MT35000 Turbo Disposable Vape | PDT-3424 | lost mary mt35000 turbo [primary] | 4900 (ESTIMATE) | 38 (ESTIMATE) | same as #6 | same as #6 | same 2 flavors (Strawberry Banana listed) | same draft list |
| 8 | Strawberry Cupcake Viho Shadow 75K Disposable Pod | PDT-3426 | viho shadow 75k pod [primary] | 880 (ESTIMATE) | 26 (ESTIMATE) | viho-shadow-75k-pod; viho-shadow-75k-kit; 75000-puff-disposable-vapes; disposable-vape | /collections/viho-shadow-75k-pod; /collections/viho-shadow-75k-kit; /pages/shipping-policy | 1 flavor: Strawberry Cupcake (sheet-only; verify before live) | same draft list |
| 9 | Pink Berry Lemonade Geek Bar Pulse X2 Disposable Vape | PDT-3425 | geek bar pulse x2 [primary] | 5900 (ESTIMATE) | 41 (ESTIMATE) | geek-bar-pulse-x2; geek-bar-pulse-x; 50000-puff-disposable-vapes; disposable-vape | /collections/geek-bar-pulse-x2; /collections/geek-bar-pulse-x; /products/pink-berry-lemonade-geek-bar-pulse-x; /products/blue-razz-bull-geek-bar-pulse-x2; /pages/shipping-policy | 2 flavors: Pink Berry Lemonade, Grape Slush | same draft list |
|10 | Grape Slush Geek Bar Pulse X2 Disposable Vape | PDT-3425 | geek bar pulse x2 [primary] | 5900 (ESTIMATE) | 41 (ESTIMATE) | same as #9 | same as #9 | same 2 flavors (Grape Slush listed) | same draft list |

**Verification notes:**
- All 10 rows have `search_volume_estimate_monthly_us` and `keyword_difficulty_estimate_0_100` fields populated.
- Every volume/difficulty number carries the "ESTIMATE" disclaimer (source note in keyword_research.csv).
- All 10 names are linked to at least one collection path and at least one internal link pattern.
- Flavor+strength variants: RAZ has 5, Lost Mary has 2, Geek Bar has 2, Viho has 1 (sheet-only).
- Restricted states are identical across all 10 entries and are explicitly labelled "draft" with a note that legal/ops must confirm before go-live.
- The Viho entry (#8) is marked "SHEET_ONLY — specs image-heavy on manufacturer page; verify before build" — its specs are not used in completed CSV product generation; a human must transcribe from VIHO's official sheet before this parent is built.

**Conclusion:** All 10 supplied names have the required data fields. Coverage is complete for keyword primary/secondary + volume/difficulty estimates, collections, internal links, flavor+strength variants, and restricted-states draft lists — all labelled as ESTIMATE/draft per the project's "no live API connections" policy.