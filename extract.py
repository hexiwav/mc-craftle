import os
import zipfile
import json
import io
import PIL.Image

mc_version = '26.3'
jar_path = 'version/' + mc_version + '.jar'
empty_item = 'minecraft:air'

with zipfile.ZipFile(jar_path, 'r') as jar:
    version_file = 'version.json'
    assert version_file in jar.namelist(), "version.json not found"
    version_data = json.loads(jar.read(version_file))
    assert version_data['world_version'] >= 3946, "version too old"
    
    item_list = []
    recipe_list = []
    def get_item_id(item):
        item_start = 'minecraft:'
        if item.startswith(item_start):
            item = item[len(item_start):]
        
        if item not in item_list:
            item_list.append(item)
        return item_list.index(item)
    assert get_item_id(empty_item) == 0

    def resolve_item_tag(item_tag):
        for item_tag_start in ['minecraft:', '#minecraft:']:
            if item_tag.startswith(item_tag_start):
                item_tag = item_tag[len(item_tag_start):]
        
        item_tag_file = 'data/minecraft/tags/item/' + item_tag + '.json'
        item_tag_data = json.loads(jar.read(item_tag_file))
        item_tag_list = []
        for item_tag in item_tag_data['values']:
            if item_tag.startswith('#'):
                item_tag_list.extend(resolve_item_tag(item_tag))
            else:
                item_tag_list.append(item_tag)
        return item_tag_list
    
    def resolve_item_or_tag(item):
        item_tag_start = '#'
        
        if type(item) == list:
            return [get_item_id(item) for item in item]
        elif item.startswith(item_tag_start):
            return [get_item_id(item) for item in resolve_item_tag(item)]
        else:
            return [get_item_id(item)]
    
    recipe_file_list = [file for file in jar.namelist() if file.startswith('data/minecraft/recipe/') and file.endswith('.json')]
    for recipe_file in recipe_file_list:
        recipe_data = json.loads(jar.read(recipe_file))
        if recipe_data['type'] == 'minecraft:crafting_shaped':
            recipe = [0, len(recipe_data['pattern']), len(recipe_data['pattern'][0]), [resolve_item_or_tag(recipe_data['key'][key] if key != ' ' else empty_item) for row in recipe_data['pattern'] for key in row], get_item_id(recipe_data['result']['id']), recipe_data['result']['count'] if 'count' in recipe_data['result'].keys() else 1]
            recipe_list.append(recipe)
        
        elif recipe_data['type'] == 'minecraft:crafting_shapeless':
            recipe = [1, 1, len(recipe_data['ingredients']), [resolve_item_or_tag(item) for item in recipe_data['ingredients']], get_item_id(recipe_data['result']['id']), recipe_data['result']['count'] if 'count' in recipe_data['result'].keys() else 1]
            recipe_list.append(recipe)
        
        elif recipe_data['type'] == 'minecraft:crafting_transmute':
            pass
        
        elif recipe_data['type'] == 'minecraft:crafting_dye':
            pass
        
        elif recipe_data['type'].startswith('minecraft:crafting_special_'):
            pass
    
    texture_size = 16
    texture_line = 16
    texture = PIL.Image.new('RGBA', (texture_line * texture_size, (len(item_list) // texture_line + 1) * texture_size), (0, 0, 0, 0))
    texture_file_start = 'assets/minecraft/textures/item/'
    texture_file_end = '.png'
    texture_file_list = [file for file in jar.namelist() if file.startswith(texture_file_start) and file.endswith(texture_file_end)]
    for texture_file in texture_file_list:
        item_name = texture_file[len(texture_file_start):-len(texture_file_end)]
        texture_stream = io.BytesIO(jar.read(texture_file))
        texture_data = PIL.Image.open(texture_stream)
        texture_data = texture_data.resize((texture_size, texture_size), PIL.Image.Resampling.NEAREST)
        if item_name in item_list:
            item_id = get_item_id(item_name)
            texture.paste(texture_data, (item_id % texture_line * texture_size, item_id // texture_line * texture_size))
    texture.save('texture.png')

    with open('script.js', 'w', encoding = 'utf-8') as file:
        file.write('let mc_version = ' + json.dumps(mc_version) + '; let item_list = ' + json.dumps(item_list) + '; let recipe_list = ' + json.dumps(recipe_list) + ';')
