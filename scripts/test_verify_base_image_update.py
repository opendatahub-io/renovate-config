import unittest
from unittest.mock import patch

from verify_base_image_update import check_file, verify


PIN = b'BASE_IMAGE="quay.io/aipcc/base-images/future-12.4-el9.6:3.5.9-123" # pin\n'
NEXT = PIN.replace(b'3.5.9-123', b'3.5.10-124')
PATH = b'build-args.model-opt/future.conf'


class TestBaseImages(unittest.TestCase):
    def test_new_variant(self):
        self.assertEqual(check_file(PATH, PIN, NEXT, 'aipcc', b'3.5'),
                         {(b'quay.io/aipcc/base-images/future-12.4-el9.6', b'3.5.10-124')})

    def test_rhel(self):
        old = b'APP_BASE_IMAGE=registry.redhat.io/rhel9-6-els/rhel:9.6-123\n'
        self.assertTrue(check_file(b'build-args/cpu.conf', old, old.replace(b'123', b'124'), 'rhel', b'9.6'))

    def test_other_changes_rejected(self):
        for new in (NEXT + b'OTHER=true\n', NEXT.replace(b'future', b'cpu'),
                    NEXT.replace(b'3.5.', b'3.6.'), NEXT.replace(b'124', b'124-test'),
                    NEXT.replace(b'10-', b'8-'), NEXT.replace(b'# pin', b'# edit'),
                    NEXT.replace(b'BASE_IMAGE', b'OTHER'), NEXT.replace(b'quay.io', b'other.io')):
            with self.subTest(new=new), self.assertRaises(ValueError):
                check_file(PATH, PIN, new, 'aipcc', b'3.5')
        with self.assertRaises(ValueError):
            check_file(b'ci/build.conf', PIN, NEXT, 'aipcc', b'3.5')

    def test_complete_diff(self):
        record = b':100644 100644 old new M\0build-args/cpu.conf\0'
        second = record.replace(b'cpu', b'model-opt')
        args = ('1' * 40, '2' * 40, 'aipcc', '3.5')
        with patch('verify_base_image_update.git', side_effect=[b'', record + second, PIN, NEXT, PIN, NEXT]) as git:
            self.assertEqual(verify(*args), 2)
            self.assertIn('--ignore-submodules=none', git.call_args_list[1].args)
        for responses in ([b'', b''], [b'', record.replace(b'100644', b'120000')],
                          [b'', record + second.replace(b'100644', b'160000'), PIN, NEXT],
                          [b'', record + second, PIN, NEXT, PIN.replace(b'future', b'other'),
                           NEXT.replace(b'future', b'other')]):
            with patch('verify_base_image_update.git', side_effect=responses), self.assertRaises(ValueError):
                verify(*args)
