# Runs inside CODESYS (ScriptEngine). Publishes the example's variables over OPC UA in a COPY of the project,
# builds it and writes an offline boot application. It does not log in to a PLC.
#
#   set HMI_CODESYS_PROJECT=C:\work\Case01.project
#   "...\CODESYS\Common\CODESYS.exe" --profile="CODESYS V3.5 SP21" --noUI --runscript=publish_symbols.py
#
# HMI_CODESYS_TEST=1 also lets OPC UA clients write the four inputs, for check-live.mjs. Never use that on a machine.
from __future__ import print_function
import os
import System

path = os.environ['HMI_CODESYS_PROJECT']
inputs = ('StartPB', 'StopHealthy', 'EStopHealthy', 'GuardHealthy')
outputs = ('Armed', 'RunRequest', 'Horn', 'Motor')
input_access = SymbolAccess.ReadWrite if os.environ.get('HMI_CODESYS_TEST') == '1' else SymbolAccess.Read

project = projects.open(path)
app = project.find('Application', True)[0]
if any(o.is_symbol_config for o in app.get_children()):
    raise RuntimeError('This project already has a symbol configuration. Use a fresh copy.')
app.create_symbol_config(False, True, System.Guid.Empty)
symbols = [o for o in app.get_children() if o.is_symbol_config][0]
variables = dict((v.name, v) for v in symbols.get_all_signatures(True)['PLC_PRG'].variables)
for name in inputs:
    variables[name].configured_access = input_access
for name in outputs:
    variables[name].configured_access = SymbolAccess.Read
project.save()
app.build()
app.create_boot_application(os.path.join(os.path.dirname(path), 'Application.app'))
for category in system.get_message_categories():
    for message in system.get_message_objects(category):
        print(message.severity, message.text)
project.save()
project.close()
