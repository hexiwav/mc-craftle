import os
import zipfile
import json

mc_version = '26.3'
jar_path = 'version/' + mc_version + '.jar'
empty_item = 'minecraft:air'

item_list = []
def get_item_id(item):
    item_start = 'minecraft:'
    if item.startswith(item_start):
        item = item[len(item_start):]
    
    if item not in item_list:
        item_list.append(item)
    return item_list.index(item)
assert get_item_id(empty_item) == 0

recipe_list = []

with zipfile.ZipFile(jar_path, 'r') as jar:
    version_file = 'version.json'
    assert version_file in jar.namelist(), "version.json not found"
    version_data = json.loads(jar.read(version_file))
    assert version_data['world_version'] >= 3946, "version too old"
    
    item_tag_dict = {}
    item_tag_begin = 'minecraft:'
    item_tag_file_start = 'data/minecraft/tags/item/'
    item_tag_file_end = '.json'
    item_tag_file_list = [file for file in jar.namelist() if file.startswith(item_tag_file_start) and file.endswith(item_tag_file_end)]
    for item_tag_file in item_tag_file_list:
        item_tag_name = item_tag_file[len(item_tag_file_start):-len(item_tag_file_end)]
        item_tag_data = json.loads(jar.read(item_tag_file))
        item_tag_dict[item_tag_begin + item_tag_name] = item_tag_data['values']
    
    def resolve_item_tag(item_tag):
        item_tag_start = '#'
        
        if type(item_tag) == list:
            return [get_item_id(item) for item in item_tag]
        elif item_tag.startswith(item_tag_start):
            return [get_item_id(item) for item in item_tag_dict[item_tag[len(item_tag_start):]]]
        else:
            return [get_item_id(item_tag)]
    
    recipe_file_list = [file for file in jar.namelist() if file.startswith('data/minecraft/recipe/') and file.endswith('.json')]
    for recipe_file in recipe_file_list:
        recipe_data = json.loads(jar.read(recipe_file))
        if recipe_data['type'] == 'minecraft:crafting_shaped':
            recipe = [0, len(recipe_data['pattern']), len(recipe_data['pattern'][0]), [resolve_item_tag(recipe_data['key'][key] if key != ' ' else empty_item) for row in recipe_data['pattern'] for key in row], get_item_id(recipe_data['result']['id']), recipe_data['result']['count'] if 'count' in recipe_data['result'].keys() else 1]
            recipe_list.append(recipe)
        
        elif recipe_data['type'] == 'minecraft:crafting_shapeless':
            recipe = [1, 1, len(recipe_data['ingredients']), [resolve_item_tag(item) for item in recipe_data['ingredients']], get_item_id(recipe_data['result']['id']), recipe_data['result']['count'] if 'count' in recipe_data['result'].keys() else 1]
            recipe_list.append(recipe)
        
        elif recipe_data['type'] == 'minecraft:crafting_transmute':
            pass
        
        elif recipe_data['type'] == 'minecraft:crafting_dye':
            pass
        
        elif recipe_data['type'].startswith('minecraft:crafting_special_'):
            pass

with open('script.js', 'w', encoding = 'utf-8') as file:
    file.write('let mc_version = ' + json.dumps(mc_version) + '; let item_list = ' + json.dumps(item_list) + '; let recipe_list = ' + json.dumps(recipe_list) + ';')
