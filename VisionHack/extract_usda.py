"""Rebuild the reviewed subset from the public 2024-10-31 USDA survey JSON archive."""
import sys,zipfile,csv,json
from pathlib import Path
# USDA food code, display name, unit class, exact source measure, aliases.
ROWS="""58112510;Steamed dumpling;piece;1 item, any size;steamed dumplings
58136110;Lo mein;cup;1 cup;
58136160;Chicken lo mein;cup;1 cup;lo mein with chicken
27360080;Chow mein with meat;cup;1 cup;
58150310;Fried rice;cup;1 cup;
58150320;Chicken fried rice;cup;1 cup;fried rice with chicken
58151100;Sushi;piece;1 piece;sushi pieces
58137210;Pad Thai;cup;1 cup;pad thai noodles
58110110;Meatless egg roll;roll;1 egg roll;vegetable egg roll
56205001;White rice;cup;1 cup, cooked;steamed white rice|cooked white rice
58106210;Cheese pizza;slice;1 piece, NFS;cheese pizza slice|slice of cheese pizza
58130011;Lasagna with meat;cup;1 cup;meat lasagna|meat lasagne
58145110;Macaroni and cheese;cup;1 cup;mac and cheese|mac n cheese
58146221;Pasta with tomato sauce;cup;1 cup;spaghetti with tomato sauce|tomato pasta
58102000;Taco;taco;1 small/regular;tacos
58102300;Burrito;burrito;1 small/regular;burritos
58102800;Enchilada;enchilada;1 enchilada, any size;enchiladas
58104105;Nachos;cup;1 cup;
58104700;Quesadilla triangle;triangle;1 triangular piece;quesadilla wedge
32129990;Scrambled eggs;egg;1 egg;
24123301;Grilled chicken breast;piece;1 medium breast;grilled skinless chicken breast
56202960;Oatmeal;cup;1 cup, cooked;cooked oatmeal
27510521;Hamburger;burger;1 hamburger;hamburgers
55101000;Plain pancakes;pancake;1 medium pancake;plain pancake
20000000;Meat (unspecified);estimate;Quantity not specified;meat
21000100;Beef (unspecified);estimate;Quantity not specified;beef
24100000;Chicken (unspecified);estimate;Quantity not specified;chicken
26100110;Fish (unspecified);estimate;Quantity not specified;fish
31102000;Cooked egg (unspecified);estimate;Quantity not specified;egg|eggs
41100990;Beans (unspecified);estimate;Quantity not specified;beans
56205000;Cooked rice (unspecified);estimate;Quantity not specified;rice
58400000;Soup (unspecified);estimate;Quantity not specified;soup
63100100;Fruit (unspecified);estimate;Quantity not specified;fruit"""
FIELDS=dict(kcal=1008,protein_g=1003,carb_g=1005,fat_g=1004,fibre_g=1079,iron_mg=1089,calcium_mg=1087,sodium_mg=1093,vit_c_mg=1162)
if __name__=='__main__':
    raw=json.load(zipfile.ZipFile(sys.argv[1]).open('surveyDownload.json'))['SurveyFoods']
    index={str(i['foodCode']):i for i in raw}
    out=[]
    for line in ROWS.splitlines():
        code,name,unit,measure,aliases=line.split(';')
        r=index[code]
        weight,=[p['gramWeight'] for p in r['foodPortions'] if p['portionDescription']==measure]
        row=dict(food_code='US'+code,dish=name,serving_unit=unit,serving_g=weight,note='',aliases=aliases,
                 description=r['description'],measure=measure,fdc_id=r['fdcId'],version='FNDDS 2021-2023')
        row['unspecified_g']=next((p['gramWeight'] for p in r['foodPortions'] if p['portionDescription']=='Quantity not specified'),'')
        nutrients={v['nutrient']['id']:v for v in r['foodNutrients']}
        for k,n in FIELDS.items():
            assert nutrients[n]['nutrient']['unitName']==('kcal' if k=='kcal' else k.split('_')[-1])
            row[k]=nutrients[n]['amount']
        out.append(row)
    with (Path(__file__).parent/'data'/'fndds.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=out[0])
        w.writeheader()
        w.writerows(out)
