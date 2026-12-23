import os
import zipfile
import json
import io
import PIL.Image

mc_version = '26.4.1'
jar_path = 'resource\\' + mc_version + '.jar'
lang_path = 'resource\\lang\\'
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
    assert version_file in file_list, 'version.json not found'
    version_data = json.loads(jar.read(version_file))
    assert version_data['world_version'] >= 3946, 'version too old'
    
    item_list = []
    recipe_list = set()
    def get_item_id(item):
        if item.startswith(namespace):
            item = item[len(namespace):]
        
        for wood_start in ['acacia_', 'birch_', 'cherry_', 'dark_oak_', 'jungle_', 'mangrove_', 'pale_oak_', 'poplar_', 'spruce_']:
            if item.endswith('roots'):
                break
            
            if item.startswith(wood_start):
                item = 'oak_' + item[len(wood_start):]
            
            stripped_wood_start = 'stripped_' + wood_start
            if item.startswith(stripped_wood_start):
                item = 'stripped_oak_' + item[len(stripped_wood_start):]
        
        for copper_start in ['exposed_', 'oxidized_', 'weathered_']:
            if item.startswith(copper_start):
                item = item[len(copper_start):]
            
            waxed_copper_start = 'waxed_' + copper_start
            if item.startswith(waxed_copper_start):
                item = 'waxed_' + item[len(waxed_copper_start):]
            
            if item.endswith('copper') and not item.endswith('chiseled_copper') and not item.endswith('cut_copper'):
                item = item + '_block'
        
        for color_start in ['black_', 'blue_', 'brown_', 'cyan_', 'gray_', 'green_', 'light_blue_', 'light_gray_', 'lime_', 'magenta_', 'orange_', 'pink_', 'purple_', 'red_', 'yellow_']:
            if item.startswith('red_nether') or item.startswith('red_sand') or item == 'blue_ice' or item.endswith('mushroom') or item.endswith('orchid') or item.endswith('petals'):
                break
            if item.endswith('egg'):
                item = 'egg'
            
            if item.startswith(color_start):
                item = 'white_' + item[len(color_start):]
        
        if item not in item_list:
            item_list.append(item)
        return item_list.index(item)
    assert get_item_id(empty_item) == 0
    
    item_tag_dict = {}
    def resolve_item_tag(item_tag):
        for item_tag_start in [namespace, '#' + namespace]:
            if item_tag.startswith(item_tag_start):
                item_tag = item_tag[len(item_tag_start):]
        
        if item_tag not in item_tag_dict.keys():
            item_tag_file = 'data/minecraft/tags/item/' + item_tag + '.json'
            item_tag_data = json.loads(jar.read(item_tag_file))
            item_tag_set = set()
            for item_tag in item_tag_data['values']:
                if item_tag.startswith('#'):
                    item_tag_set.update(resolve_item_tag(item_tag))
                else:
                    item_tag_set.add(item_tag)
            item_tag_dict[item_tag] = item_tag_set
        return item_tag_dict[item_tag]
    
    def resolve_item_or_tag(item):
        item_tag_start = '#'
        
        if type(item) == list:
            return tuple([get_item_id(item) for item in item])
        elif item.startswith(item_tag_start):
            return tuple([get_item_id(item) for item in resolve_item_tag(item)])
        else:
            return tuple([get_item_id(item)])
    
    recipe_file_list = [file for file in file_list if file.startswith('data/minecraft/recipe/') and file.endswith('.json')]
    for recipe_file in recipe_file_list:
        recipe_data = json.loads(jar.read(recipe_file))
        if recipe_data['type'] == 'minecraft:crafting_shaped':
            recipe = (0, len(recipe_data['pattern']), len(recipe_data['pattern'][0]), tuple([resolve_item_or_tag(recipe_data['key'][key] if key != ' ' else empty_item) for row in recipe_data['pattern'] for key in row]), get_item_id(recipe_data['result']['id']), recipe_data['result']['count'] if 'count' in recipe_data['result'].keys() else 1)
            recipe_list.add(recipe)
        
        elif recipe_data['type'] == 'minecraft:crafting_shapeless':
            recipe = (1, 1, len(recipe_data['ingredients']), tuple([resolve_item_or_tag(item) for item in recipe_data['ingredients']]), get_item_id(recipe_data['result']['id']), recipe_data['result']['count'] if 'count' in recipe_data['result'].keys() else 1)
            recipe_list.add(recipe)
        
        elif recipe_data['type'] == 'minecraft:crafting_transmute':
            pass
        
        elif recipe_data['type'] == 'minecraft:crafting_dye':
            pass
        
        elif recipe_data['type'].startswith('minecraft:crafting_special_'):
            pass
    
    recipe_list = list(recipe_list)
    
    texture_size = 18
    texture_size_inner = 16
    texture_size_border = 1
    texture_line = 16
    texture = PIL.Image.new('RGBA', (texture_line * texture_size, ((len(item_list) - 1) // texture_line + 2) * texture_size), (0, 0, 0, 0))
    
    missing = []
    def get_texture(name, /, crop = None, resize = (texture_size_inner, texture_size_inner)):
        #print('get_texture', name)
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
            raise Bad('get_texture', name, 'no_file', crop, resize)
    
    def get_block_model(name, /, texture_list = {}, face_list = ['north', 'east', 'up']):
        #print('get_block_model', name, texture_list)
        if name.startswith(namespace):
            name = name[len(namespace):]
        model_file = 'assets/minecraft/models/' + name + '.json'
        
        if model_file in file_list:
            model_data = json.loads(jar.read(model_file))
            if 'textures' in model_data.keys():
                texture_list = texture_list.copy()
                for texture_name in model_data['textures'].keys():
                    if type(model_data['textures'][texture_name]) == dict:
                        texture_list[texture_name] = model_data['textures'][texture_name]['sprite']
                    elif model_data['textures'][texture_name].startswith('#'):
                        if model_data['textures'][texture_name][1:] in texture_list.keys():
                            texture_list[texture_name] = texture_list[model_data['textures'][texture_name][1:]]
                    else:
                        texture_list[texture_name] = model_data['textures'][texture_name]
            
            if 'elements' in model_data.keys():
                texture = PIL.Image.new('RGBA', (texture_size_inner, texture_size_inner), (0, 0, 0, 0))
                
                for face in face_list:
                    model_element_valid = False
                    
                    for model_element in model_data['elements']:
                        if face in model_element['faces'].keys():
                            flip = [False, False]
                            
                            model_uv = (0, 0, 16, 16)
                            if face == 'north':
                                model_uv = (16 - model_element['to'][0], 16 - model_element['to'][1], 16 - model_element['from'][0], 16 - model_element['from'][1])
                            elif face == 'south':
                                model_uv = (model_element['from'][0], 16 - model_element['to'][1], model_element['to'][0], 16 - model_element['from'][1])
                            elif face == 'up':
                                model_uv = (model_element['from'][0], model_element['from'][2], model_element['to'][0], model_element['to'][2])
                            elif face == 'down':
                                model_uv = (model_element['from'][0], 16 - model_element['to'][2], model_element['to'][0], 16 - model_element['from'][2])
                            elif face == 'east':
                                model_uv = (16 - model_element['to'][2], 16 - model_element['to'][1], 16 - model_element['from'][2], 16 - model_element['from'][1])
                            elif face == 'west':
                                model_uv = (model_element['from'][2], 16 - model_element['to'][1], model_element['to'][2], 16 - model_element['from'][1])
                            if model_uv[0] > model_uv[2]:
                                flip[0] = not flip[0]
                                model_uv = (model_uv[2], model_uv[1], model_uv[0], model_uv[3])
                            if model_uv[1] > model_uv[3]:
                                flip[1] = not flip[1]
                                model_uv = (model_uv[0], model_uv[3], model_uv[2], model_uv[1])
                            
                            texture_uv = model_uv
                            model_uv = (parse_int(model_uv[0] / 16 * texture_size_inner), parse_int(model_uv[1] / 16 * texture_size_inner))
                            
                            if 'uv' in model_element['faces'][face].keys():
                                texture_uv = model_element['faces'][face]['uv']
                            if texture_uv[0] > texture_uv[2]:
                                flip[0] = not flip[0]
                                texture_uv = (texture_uv[2], texture_uv[1], texture_uv[0], texture_uv[3])
                            if texture_uv[1] > texture_uv[3]:
                                flip[1] = not flip[1]
                                texture_uv = (texture_uv[0], texture_uv[3], texture_uv[2], texture_uv[1])
                            texture_uv = (parse_int(texture_uv[0] / 16 * texture_size_inner), parse_int(texture_uv[1] / 16 * texture_size_inner), parse_int(texture_uv[2] / 16 * texture_size_inner), parse_int(texture_uv[3] / 16 * texture_size_inner))
                            
                            model_texture_name = model_element['faces'][face]['texture']
                            if model_texture_name == 'all':
                                model_texture_name = name
                            if model_texture_name.startswith('#'):
                                model_texture_name = texture_list[model_texture_name[1:]]
                            
                            model_texture = get_texture(model_texture_name, resize = None)
                            model_texture = model_texture.resize((texture_size_inner, texture_size_inner), PIL.Image.Resampling.NEAREST)
                            model_texture = model_texture.crop(texture_uv)
                            if flip[0]:
                                model_texture = model_texture.transpose(PIL.Image.Transpose.FLIP_LEFT_RIGHT)
                            if flip[1]:
                                model_texture = model_texture.transpose(PIL.Image.Transpose.FLIP_TOP_BOTTOM)
                            
                            texture.paste(model_texture, model_uv)
                            model_element_valid = True
                    
                    if model_element_valid:
                        return texture
                
                raise Bad('get_block_model', name, 'no_face', texture_list)
                
            elif 'parent' in model_data.keys():
                return get_block_model(model_data['parent'], texture_list, face_list)
            
            else:
                raise Bad('get_block_model', name, 'no_model', texture_list)
        else:
            raise Bad('get_block_model', name, 'no_file', texture_list)
    
    def get_item_model(name):
        #print('get_item_model', name)
        if name.startswith(namespace):
            name = name[len(namespace):]
        model_file = 'assets/minecraft/models/' + name + '.json'
        
        if model_file in file_list:
            model_data = json.loads(jar.read(model_file))
            if 'textures' in model_data.keys() and 'layer0' in model_data['textures'].keys():
                return get_texture(model_data['textures']['layer0'])
            else:
                raise Bad('get_item_model', name, 'no_texture')
        else:
            raise Bad('get_item_model', name, 'no_file')
    
    def get_item_texture(item):
        #print('get_item_texture', item)
        if item == 'air':
            return PIL.Image.new('RGBA', (texture_size, texture_size), (0, 0, 0, 0))
        
        if item == 'dried_ghast':
            return get_block_model('block/dried_ghast_hydration_0')
        
        if item == 'respawn_anchor':
            return get_block_model('block/respawn_anchor_4')
        
        if item == 'shelf_mushroom':
            return get_block_model('block/shelf_mushroom_stage1')
        
        if item == 'scaffolding':
            return get_block_model('block/scaffolding_stable')
        
        if item == 'beehive':
            return get_block_model('block/beehive_honey')
        
        if item == 'heavy_core':
            return get_block_model('block/heavy_core')
        
        wax_start = 'waxed_'
        if item.startswith(wax_start):
            return get_item_texture(item[len(wax_start):])
        
        if item.endswith('_log') or item.endswith('_stem') or item.endswith('_button'):
            return get_block_model('block/' + item, face_list = ['up'])
        
        if item.endswith('_bed'):
            return get_block_model('block/' + item + '_head', face_list = ['up']) # todo: straw bed
        
        if item.endswith('_wall') or item.endswith('_fence'):
            return get_block_model('block/' + item + '_post')
        
        if item.endswith('_shelf'):
            return get_texture('block/' + item, crop = (0, 0, texture_size_inner, texture_size_inner))
        
        if item.startswith('leather_'):
            return PIL.Image.alpha_composite(get_texture('item/' + item).convert('RGBA'), get_texture('item/' + item + '_overlay').convert('RGBA'))
        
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
    texture.paste(get_texture('gui/sprites/icon/language', resize = None), (7 * texture_size + texture_size_border, last_row * texture_size + texture_size_border))
    
    texture.save('texture.png')
    
    english_translate_list = []
    english_data = json.loads(jar.read('assets/minecraft/lang/en_us.json'))
    for item in item_list:
        if item == 'air':
            english_translate_list.append(english_data['language.name'] + ' (' + english_data['language.region'] + ')')
        elif 'item.minecraft.' + item in english_data.keys():
            english_translate_list.append(english_data['item.minecraft.' + item])
        elif 'block.minecraft.' + item in english_data.keys():
            english_translate_list.append(english_data['block.minecraft.' + item])
        else:
            raise Bad('item_english_translate', item)
    with open('locale\\en_us.json', 'w', encoding = 'utf-8') as file:
        file.write(json.dumps(english_translate_list))

locale_list = [['en_us', english_translate_list[0]]]
for lang_file in os.listdir(lang_path):
    lang_file_end = '.json'
    if lang_file.endswith(lang_file_end):
        lang = lang_file[:-len(lang_file_end)]
        lang_translate_list = []
        with open(os.path.join(lang_path, lang_file)) as file:
            lang_data = json.loads(file.read())
        try:
            for item in item_list:
                if item == 'air':
                    lang_translate_list.append(lang_data['language.name'] + ' (' + lang_data['language.region'] + ')')
                elif 'item.minecraft.' + item in lang_data.keys():
                    lang_translate_list.append(lang_data['item.minecraft.' + item])
                elif 'block.minecraft.' + item in lang_data.keys():
                    lang_translate_list.append(lang_data['block.minecraft.' + item])
                else:
                    raise Bad('item_language_translate', item, lang_file)
        except Bad:
            pass
        locale_list.append([lang, lang_translate_list[0]])
        with open('locale\\' + lang + '.json', 'w', encoding = 'utf-8') as file:
            file.write(json.dumps(lang_translate_list))
print(locale_list)

with open('script.js', 'w', encoding = 'utf-8') as file:
    file.write('let mc_version = ' + json.dumps(mc_version)
    + '; let item_list = ' + json.dumps(item_list)
    + '; let recipe_list = ' + json.dumps(recipe_list)
    + '; let locale_list = ' + json.dumps(locale_list)
    + ';')
