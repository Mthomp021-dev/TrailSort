import csv
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import csv_file_maker as animal_sorter


class TestAnimalSorter(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        root = Path(self.temp_dir.name)
        self.csv_dir = root / 'csv'
        self.image_dir = root / 'animal_images'
        self.csv_dir.mkdir()
        self.image_dir.mkdir()
        self.patch_csv = patch.object(animal_sorter, 'csv_folder', str(self.csv_dir))
        self.patch_images = patch.object(animal_sorter, 'image_folder', str(self.image_dir))
        self.patch_csv.start()
        self.patch_images.start()
        self.addCleanup(self.patch_csv.stop)
        self.addCleanup(self.patch_images.stop)
        for category in animal_sorter.categories:
            (self.image_dir / category).mkdir()

    def make_image(self, filename, content=b'fake image content'):
        path = Path(self.temp_dir.name) / filename
        path.write_bytes(content)
        return path

    def test_create_csv_writes_header_and_rows(self):
        data = [['Bear', 'bear.jpg', 'animal_images/Bear/bear.jpg']]
        animal_sorter.create_csv(data)
        with (self.csv_dir / '1.csv').open(newline='', encoding='utf-8') as f:
            self.assertEqual(list(csv.reader(f)),
                             [['Animal', 'Image Name', 'Image Path'], *data])

    def test_create_csv_uses_next_available_number(self):
        (self.csv_dir / '1.csv').write_text('existing', encoding='utf-8')
        animal_sorter.create_csv([])
        self.assertTrue((self.csv_dir / '2.csv').exists())
        self.assertEqual((self.csv_dir / '1.csv').read_text(), 'existing')

    def test_add_animal_missing_file(self):
        with patch('builtins.input', return_value=str(self.image_dir / 'missing.jpg')):
            self.assertIsNone(animal_sorter.add_animal())

    def test_add_animal_unknown_category(self):
        image = self.make_image('rabbit.jpg')
        with patch('builtins.input', return_value=str(image)):
            self.assertIsNone(animal_sorter.add_animal())

    def test_add_animal_recognizes_each_category(self):
        for category in animal_sorter.categories:
            with self.subTest(category=category):
                image = self.make_image(category.lower() + '.jpg')
                with patch('builtins.input', return_value=str(image)):
                    result = animal_sorter.add_animal()
                self.assertIsNotNone(result)
                self.assertEqual(result[0], category)
                self.assertTrue(Path(result[2]).exists())
                self.assertEqual(Path(result[2]).read_bytes(), image.read_bytes())

    def test_add_animal_avoids_overwriting_duplicate(self):
        image = self.make_image('bear.jpg')
        with patch('builtins.input', return_value=str(image)):
            first = animal_sorter.add_animal()
        with patch('builtins.input', return_value=str(image)):
            second = animal_sorter.add_animal()
        self.assertEqual(first[1], 'bear.jpg')
        self.assertEqual(second[1], 'bear_1.jpg')
        self.assertTrue(Path(first[2]).exists())
        self.assertTrue(Path(second[2]).exists())

    def test_add_animal_accepts_quoted_path(self):
        image = self.make_image('deer.jpg')
        with patch('builtins.input', return_value=f'"{image}"'):
            result = animal_sorter.add_animal()
        self.assertEqual(result[0], 'Deer')

    def test_main_save_and_exit(self):
        image = self.make_image('elk.jpg')
        with patch('builtins.input', side_effect=['1', str(image), '2', '3']):
            animal_sorter.main()
        self.assertTrue((self.csv_dir / '1.csv').exists())
        self.assertFalse((self.csv_dir / '2.csv').exists())

    def test_main_exit_saves_unsaved_data(self):
        image = self.make_image('coyote.jpg')
        with patch('builtins.input', side_effect=['1', str(image), '3']):
            animal_sorter.main()
        self.assertTrue((self.csv_dir / '1.csv').exists())

    def test_main_save_with_no_animals(self):
        with patch('builtins.input', side_effect=['2', '3']):
            animal_sorter.main()
        self.assertEqual(list(self.csv_dir.glob('*.csv')), [])

    def test_main_invalid_menu_option(self):
        with patch('builtins.input', side_effect=['invalid', '3']):
            animal_sorter.main()
        self.assertEqual(list(self.csv_dir.glob('*.csv')), [])


if __name__ == '__main__':
    unittest.main()
