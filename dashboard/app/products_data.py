"""Fact-locked supplied data for the assessment run (no invented specs).
Full records live in ../../test2_product_seo/data/ — this module mirrors the completed parents for the demo API."""
WARNING = "WARNING: This product contains nicotine. Nicotine is an addictive chemical."
RESTRICTED_STATES = ["AR","CA","CT","DC","GA","HI","LA","MA","ME","NE","NJ","NY","OH","OR","RI","SD","UT","VT"]  # draft, legal to confirm

PARENTS = {
 "PDT-3423": {"key":"raz","line":"RAZ RYL Vue 70K Replacement Pod","slug":"raz-ryl-vue-70k-replacement-pod",
   "price":21.99,"sale_price":18.99,"source_url":"https://www.raz-vape.com/products/raz-ryl-vue-70k-replacement-pod",
   "specs":{"puffs":"Up to 70,000 Normal / ~35,000 Boost","e_liquid":"16 mL prefilled sealed pod","nicotine":"5% (50 mg/mL)","coil":"Dual 0.6 ohm mesh","airflow":"Adjustable","fit":"RAZ VUE 50K / 70K base (pod only)"},
   "flavors":["Bitch Please!","Blueberry Watermelon","Blue Raz Blackberry","Blue Raz Dragonade","Pretty in Pink"],
   "meta_title":"RAZ RYL Vue 70K Pod | 70,000 Puffs | VapeBarUSA.com","status":"FULLY_COMPLETED"},
 "PDT-3424": {"key":"lm","line":"Lost Mary MT35000 Turbo Disposable Vape","slug":"lost-mary-mt35000-turbo-disposable-vape",
   "price":24.99,"sale_price":20.99,"source_url":"https://www.lostmary.com/product/mt35000-turbo.html",
   "specs":{"puffs":"Up to 35,000 (mode-dependent)","e_liquid":"18 mL prefilled","nicotine":"5% (50 mg/mL)","battery":"1000 mAh USB-C","display":"Blend-in display","size":"106 x 43 x 23 mm"},
   "flavors":["Polar Mint","Strawberry Banana"],
   "meta_title":"Lost Mary MT35000 Turbo | 35,000 Puffs | VapeBarUSA.com","status":"FULLY_COMPLETED"},
 "PDT-3425": {"key":"geek","line":"Geek Bar Pulse X2 Disposable Vape","slug":"geek-bar-pulse-x2-disposable-vape",
   "price":29.99,"sale_price":24.99,"source_url":"https://www.geekbar.com/product/PULSE-X-2.html",
   "specs":{"puffs":"Up to 50,000 Regular / ~25,000 Pulse (consensus)","e_liquid":"18 mL prefilled","nicotine":"5% (50 mg/mL)","battery":"1000 mAh USB-C","coil":"0.6 ohm dual mesh","display":"3D curved screen"},
   "flavors":["Pink Berry Lemonade","Grape Slush"],
   "meta_title":"Geek Bar Pulse X2 | 50,000 Puffs | VapeBarUSA.com","status":"FULLY_COMPLETED"},
 "PDT-3426": {"key":"viho","line":"Viho Shadow 75K Disposable Pod","slug":"viho-shadow-75k-disposable-pod",
   "price":19.99,"sale_price":14.99,"source_url":"https://vihovape.com/shadow",
   "specs":{"puffs":"Up to 75,000 Normal (VERIFY)","e_liquid":"20 mL (VERIFY)","nicotine":"5% (VERIFY)"},
   "flavors":["Strawberry Cupcake"],
   "meta_title":"Viho Shadow 75K Pod | 75,000 Puffs | VapeBarUSA.com","status":"SHEET_ONLY_VERIFY_BEFORE_BUILD"},
}
# map supplied flavor -> parent sku
FLAVOR_TO_PARENT = {f: sku for sku,p in PARENTS.items() for f in p["flavors"]}

FLAVOR_SUFFIX = {"Bitch Please!":"BP","Blueberry Watermelon":"BW","Blue Raz Blackberry":"BRB","Blue Raz Dragonade":"BRD","Pretty in Pink":"PP","Polar Mint":"PM","Strawberry Banana":"SB","Strawberry Cupcake":"SC","Pink Berry Lemonade":"PBL","Grape Slush":"GS"}
