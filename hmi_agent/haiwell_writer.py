"""Offline package writer. Never launches Haiwell, imports a project or executes scripts."""
import argparse
from pathlib import Path
import xml.etree.ElementTree as ET

from .haiwell_export import export_bundle, plan
from .server import READ_ONLY, _result
from .writer_session import WriterSession

EMPTY = {'type': 'object', 'properties': {}, 'additionalProperties': False}
PREVIEW = {'name': 'haiwell_preview_cp2e', 'inputSchema': EMPTY, 'annotations': READ_ONLY,
           'description': 'Check the reviewed CP2E example and preview local Sim tags. No PLC or editor.'}
EXPORT = {'name': 'haiwell_export_cp2e', 'inputSchema': EMPTY,
          'annotations': {**READ_ONLY, 'readOnlyHint': False, 'idempotentHint': False},
          'description': 'Once after matching preview, create and inspect a new offline .hwExport candidate, '
                         'tag list, SVG and (replay profile only) task source. No native import, compile or device access.'}


class HaiwellWriter(WriterSession):
    def __init__(self, source, root=None, *, pc_display=False):
        super().__init__('haiwell-export', [PREVIEW] if root is None else [PREVIEW, EXPORT])
        self.source = source
        self.pc_display = pc_display
        self.root = root
        self.preview = None

    def call(self, name, arguments):
        try:
            preview = name == PREVIEW['name']
            if preview:
                self.preview = None
            elif self.spent:
                raise ValueError('Export authorization spent')
            else:
                self.spent = True
            if arguments != {}:
                raise ValueError('No tool arguments accepted; select paths only at launch')
            wanted = plan(self.source, pc_display=self.pc_display)
            if preview:
                self.preview = wanted
                return _result(wanted)
            if wanted != self.preview:
                raise ValueError('A matching Haiwell preview is required')
            if self.root.is_relative_to(self.source):
                raise ValueError('Keep the output workspace outside the PLC example')
            receipt = export_bundle(self.root, wanted)
            if plan(self.source, pc_display=self.pc_display) != wanted:
                raise ValueError('Source changed during export; discard the candidate')
            return _result(receipt)
        except (ValueError, ET.ParseError) as exc:
            return _result({'error': str(exc)}, is_error=True)
        except OSError as exc:
            return _result({'error': f'{type(exc).__name__}: check source and workspace permissions'}, is_error=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--cp2e-source', required=True, type=Path, help='Absolute reviewed ping-pong example directory')
    parser.add_argument('--root', type=Path, help='Existing local output workspace (required with --allow-write)')
    parser.add_argument('--allow-write', action='store_true', help='Allow one new offline bundle after preview')
    parser.add_argument('--pc-display', action='store_true', help='1920x1080 Main_display, six lamps, no replay task')
    options = parser.parse_args()
    if options.allow_write != (options.root is not None):
        parser.error('Supply --root and --allow-write together, or neither for preview only')
    HaiwellWriter(options.cp2e_source, options.root, pc_display=options.pc_display).serve()


if __name__ == '__main__':
    main()
