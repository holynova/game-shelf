import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from desktop_metadata import installed_hints, lookup, verified_item


class MetadataTests(unittest.TestCase):
    def test_versioned_folder_and_conflicting_steam_id(self):
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp)
            folder=base/'FHUOR'
            data=folder/'MilkGame_Data'
            steam=data/'Plugins/x86_64/steam_settings'
            steam.mkdir(parents=True)
            (steam/'steam_appid.txt').write_text('2911280')
            (data/'app.info').write_text('Storytaco\nMilkGame')
            game={'title':'FHUOR','paths':[str(folder/'MilkGame.exe')]}
            names,hint,_,confirmed=installed_hints(game,{base})
            self.assertEqual((hint,confirmed),('2911280',('3021100','Five Hearts Under One Roof')))
            with patch('desktop_metadata.request_json',return_value={}),patch('desktop_metadata.read',return_value=b''),patch('desktop_metadata.thumb',return_value=b'cover'):
                details,image=lookup(game)
            self.assertEqual((details['appid'],image),('3021100',b'cover'))
            names,_,_,_=installed_hints({'title':'Card Survival Tropical Island v1.05o','paths':[]},{base})
            self.assertEqual(names[0],'Card Survival Tropical Island')
        with patch('desktop_metadata.store_items',return_value=[dict(type=0,appid=2911280,name='Master of Love')]):
            self.assertIsNone(verified_item(['2911280'],{'fhuor','milkgame'},''))
        with patch('desktop_metadata.store_items',return_value=[dict(type=0,appid=1694420,name='Card Survival: Tropical Island')]):
            self.assertIsNotNone(verified_item(['1694420'],{'cardsurvivaltropicalisland'},''))

    def test_packaged_console_art_requires_a_matching_game(self):
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp)
            folder=base/'Adventure'
            meta=folder/'PPSA00001'/'sce_sys'
            meta.mkdir(parents=True)
            data={'localizedParameters':{'en-US':{'titleName':'Adventure'},'zh-Hans':{'titleName':'冒险'}}}
            (meta/'param.json').write_text(json.dumps(data),encoding='utf8')
            Image.new('RGB',(80,80)).save(meta/'icon0.png')
            game={'title':'Adventure','paths':[str(folder/'Launcher.exe')]}
            _,_,result,_=installed_hints(game,{base})
            self.assertEqual(result[0]['zh'],'冒险')
            self.assertTrue(result[1].startswith(b'RIFF'))
            game['title']='Other'
            self.assertIsNone(installed_hints(game,{base})[2])
