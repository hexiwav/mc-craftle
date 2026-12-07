import os
import zipfile
import json
import io
import PIL.Image

mc_version = '26.3'
jar_path = 'resource/' + mc_version + '.jar'
namespace = 'minecraft:'
empty_item = 'minecraft:air'

class Bad(Exception):
    pass

def parse_int(x):
    if 0.49 < x - int(x) < 0.51:
        return int(x + 1) // 2 * 2
    else:
        return int(x + 0.5)    

with zipfile.ZipFile(jar_path, 'r') as jar:
    file_list = list(jar.namelist());
    version_file = 'version.json'
    assert version_file in file_list, "version.json not found"
    version_data = json.loads(jar.read(version_file))
    assert version_data['world_version'] >= 3946, "version too old"
    
    item_list = []
    recipe_list = []
    def get_item_id(item):
        if item.startswith(namespace):
            item = item[len(namespace):]
        
        if item not in item_list:
            item_list.append(item)
        return item_list.index(item)
    assert get_item_id(empty_item) == 0

    def resolve_item_tag(item_tag):
        for item_tag_start in [namespace, '#' + namespace]:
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
    
    recipe_file_list = [file for file in file_list if file.startswith('data/minecraft/recipe/') and file.endswith('.json')]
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
    
    texture_size = 18
    texture_size_inner = 16
    texture_size_border = 1
    texture_line = 16
    texture = PIL.Image.new('RGBA', (texture_line * texture_size, ((len(item_list) - 1) // texture_line + 2) * texture_size), (0, 0, 0, 0))
    
    missing = []
    def get_texture(name, /, crop = None, resize = (texture_size_inner, texture_size_inner)):
        if name.startswith(namespace):
            name = name[len(namespace):]
        texture_file = 'assets/minecraft/textures/' + name + '.png'
        if texture_file in file_list:
            texture_stream = io.BytesIO(jar.read(texture_file))
            texture_data = PIL.Image.open(texture_stream)
            if crop != None:
                texture_data = texture_data.crop(crop)
            else:
                texture_data = texture_data.crop((0, 0, texture_data.size[0], texture_data.size[0]))
            if resize != None:
                texture_data = texture_data.resize(resize, PIL.Image.Resampling.NEAREST)
            return texture_data
        else:
            raise Bad()
    
    def get_block_model(name, /, texture_list = {}, face_list = ['north', 'east', 'up']):
        if name.startswith(namespace):
            name = name[len(namespace):]
        model_file = 'assets/minecraft/models/' + name + '.json'
        
        if model_file in file_list:
            model_data = json.loads(jar.read(model_file))
            if 'textures' in model_data.keys():
                texture_list = texture_list.copy()
                texture_list.update(model_data['textures'])
                texture_list_old = {}
                
                while texture_list != texture_list_old:
                    texture_list_old = texture_list.copy()
                    for texture_name in texture_list:
                        if type(texture_list[texture_name]) == dict:
                            texture_list[texture_name] = texture_list[texture_name]['sprite']
                        if texture_list[texture_name].startswith('#'):
                            texture_list[texture_name] = texture_list[texture_list[texture_name][1:]]
            
            if 'elements' in model_data.keys():
                texture = PIL.Image.new('RGBA', (texture_size_inner, texture_size_inner), (0, 0, 0, 0))
                
                for model_element in model_data['elements']:
                    model_element_valid = False
                    for face in face_list:
                        if face in model_element['faces'].keys():
                            if 'uv' in model_element['faces'][face].keys():
                                model_uv = model_element['faces'][face]['uv']
                            else:
                                model_uv = (0, 0, 16, 16)
                            if model_uv[0] > model_uv[2]:
                                model_uv = (model_uv[2], model_uv[1], model_uv[0], model_uv[3])
                            if model_uv[1] > model_uv[3]:
                                model_uv = (model_uv[0], model_uv[3], model_uv[2], model_uv[1])
                            
                            model_texture_name = model_element['faces'][face]['texture']
                            if model_texture_name.startswith('#'):
                                model_texture_name = texture_list[model_texture_name[1:]]
                            
                            model_uv = (parse_int(model_uv[0] / 16 * texture_size_inner), parse_int(model_uv[1] / 16 * texture_size_inner), parse_int(model_uv[2] / 16 * texture_size_inner), parse_int(model_uv[3] / 16 * texture_size_inner))
                            model_texture = get_texture(model_texture_name, resize = None)
                            model_texture = model_texture.resize((texture_size_inner, texture_size_inner), PIL.Image.Resampling.NEAREST)
                            
                            model_texture = model_texture.crop(model_uv)
                            texture.paste(model_texture, (model_uv[0], model_uv[1]))
                            model_element_valid = True
                            break
                    
                    if not model_element_valid:
                        raise Bad()
                
                return texture
                
            elif 'parent' in model_data.keys():
                return get_block_model(model_data['parent'], texture_list, face_list)
            
            else:
                raise Bad()
        else:
            raise Bad()
    
    def get_item_model(name):
        if name.startswith(namespace):
            name = name[len(namespace):]
        model_file = 'assets/minecraft/models/' + name + '.json'
        
        if model_file in file_list:
            model_data = json.loads(jar.read(model_file))
            if 'textures' in model_data.keys() and 'layer0' in model_data['textures'].keys():
                return get_texture(model_data['textures']['layer0'])
            else:
                raise Bad()
        else:
            raise Bad()
    
    def get_item_texture(item):
        if item == 'air':
            return PIL.Image.new('RGBA', (texture_size, texture_size), (0, 0, 0, 0))
        
        if item == 'dried_ghast':
            return get_block_model('block/dried_ghast_hydration_0')
        
        if item == 'anvil':
            return get_block_model('block/anvil', face_list = ['east']).transpose(PIL.Image.Transpose.ROTATE_90)
        
        if item == 'respawn_anchor':
            return get_block_model('block/respawn_anchor_4')
        
        if item == 'shelf_mushroom':
            return get_block_model('block/shelf_mushroom_stage1')
        
        if item == 'scaffolding':
            return get_block_model('block/scaffolding_stable')
        
        if item == 'beehive':
            return get_block_model('block/beehive_honey')
        
        wax_start = 'waxed_'
        if item.startswith(wax_start):
            return get_item_texture(item[len(wax_start):])
        
        if item.endswith('_log') or item.endswith('_stem'):
            return get_texture('block/' + item + '_top')
        
        try:
            return get_item_model('item/' + item)
        except Bad:
            pass
        
        try:
            return get_block_model('block/' + item)
        except Bad:
            pass
        
        try:
            return get_texture('block/' + item)
        except Bad:
            pass
        
        try:
            return get_texture('block/' + item + '_head_up') # bed
        except Bad:
            pass
        
        try:
            return get_texture('item/' + item + '_00') # clock and compass
        except Bad:
            pass
        
        try:
            return get_block_model('block/' + item + '_side')
        except Bad:
            pass
        
        missing.append(item)
        texture = PIL.Image.new('RGBA', (texture_size_inner, texture_size_inner), (0, 0, 0, 0))
        return texture
    
    for item_id in range(len(item_list)):
        item = item_list[item_id]
        item_texture = get_item_texture(item)
        texture.paste(item_texture, (item_id % texture_line * texture_size + texture_size_border, item_id // texture_line * texture_size + texture_size_border))
    
    print(missing)
    print('missing:', len(missing), '/', len(item_list))
    
    last_row = (len(item_list) - 1) // texture_line + 1
    texture.paste(get_texture('gui/container/inventory', crop = (79, 101, 97, 119), resize = (texture_size, texture_size)), (0, last_row * texture_size))
    texture.paste(PIL.Image.new('RGBA', (texture_size, texture_size), (255, 127, 127, 127)), (1 * texture_size, last_row * texture_size))
    texture.paste(PIL.Image.new('RGBA', (texture_size, texture_size), (255, 255, 127, 127)), (2 * texture_size, last_row * texture_size))
    texture.paste(PIL.Image.new('RGBA', (texture_size, texture_size), (127, 255, 127, 127)), (3 * texture_size, last_row * texture_size))
    texture.paste(PIL.Image.new('RGBA', (texture_size, texture_size), (127, 255, 255, 127)), (4 * texture_size, last_row * texture_size))
    texture.paste(PIL.Image.new('RGBA', (texture_size, texture_size), (127, 127, 255, 127)), (5 * texture_size, last_row * texture_size))
    texture.paste(PIL.Image.new('RGBA', (texture_size, texture_size), (255, 127, 255, 127)), (6 * texture_size, last_row * texture_size))
    
    texture.save('texture.png')

    with open('script.js', 'w', encoding = 'utf-8') as file:
        file.write('let mc_version = ' + json.dumps(mc_version) + '; let item_list = ' + json.dumps(item_list) + '; let recipe_list = ' + json.dumps(recipe_list) + ';')
