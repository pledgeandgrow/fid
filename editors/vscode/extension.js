// Starts `fid lsp` for .fd files. Highlighting comes from the bundled
// TextMate grammar and needs nothing else; everything smarter
// (diagnostics, completion, hover, rename, formatting, ...) is the
// compiler's own language server, so the server must start for them.
// FC147: the `fid` debugger runs `fid debug <program> --dap`, a Debug
// Adapter Protocol server over stdio (compiler/debugger.fd).
const vscode = require('vscode');
const { LanguageClient, TransportKind } = require('vscode-languageclient/node');

let client;

function activate(context) {
  const command = vscode.workspace.getConfiguration('fid').get('server.path', 'fid');
  activateDebugger(context);
  const server = { command, args: ['lsp'], transport: TransportKind.stdio };
  client = new LanguageClient('fid', 'Fid', { run: server, debug: server }, {
    documentSelector: [{ scheme: 'file', language: 'fid' }],
    outputChannelName: 'Fid',
  });
  context.subscriptions.push(client);
  client.start().catch(async (err) => {
    const pick = await vscode.window.showErrorMessage(
      `Fid: could not start "${command} lsp" — diagnostics, completion and hover need the Fid compiler.`,
      'Install Fid',
      'Open Settings',
      'Details'
    );
    if (pick === 'Install Fid') {
      vscode.env.openExternal(vscode.Uri.parse('https://fid-lang.org/docs/install'));
    } else if (pick === 'Open Settings') {
      vscode.commands.executeCommand('workbench.action.openSettings', 'fid.server.path');
    } else if (pick === 'Details') {
      vscode.window.showErrorMessage(`Fid language server failed to start: ${err.message}`, { modal: true });
    }
  });
}

// FC147: `fid debug <program> --dap`. The program goes on the command line
// too: `fid debug` reads the file before it reads the launch request.
class FidDebugAdapterFactory {
  createDebugAdapterDescriptor(session) {
    const fid = vscode.workspace.getConfiguration('fid').get('server.path', 'fid');
    const program = session.configuration.program;
    const cwd = session.workspaceFolder ? session.workspaceFolder.uri.fsPath : undefined;
    return new vscode.DebugAdapterExecutable(fid, ['debug', program, '--dap'], cwd ? { cwd } : {});
  }
}

// A launch.json-less F5 on a .fd file debugs that file; a configuration
// without a program takes the active editor's.
class FidDebugConfigurationProvider {
  resolveDebugConfiguration(folder, config) {
    if (!config.type && !config.request && !config.name) {
      const editor = vscode.window.activeTextEditor;
      if (editor && editor.document.languageId === 'fid') {
        config.type = 'fid';
        config.name = 'Debug Fid file';
        config.request = 'launch';
        config.program = '${file}';
        config.stopOnEntry = false;
      }
    }
    if (!config.program) {
      const editor = vscode.window.activeTextEditor;
      if (editor && editor.document.languageId === 'fid') {
        config.program = editor.document.fileName;
      } else {
        return vscode.window.showErrorMessage('Fid: no program to debug (set "program" in launch.json).').then(() => undefined);
      }
    }
    return config;
  }
}

function activateDebugger(context) {
  context.subscriptions.push(
    vscode.debug.registerDebugAdapterDescriptorFactory('fid', new FidDebugAdapterFactory()),
    vscode.debug.registerDebugConfigurationProvider('fid', new FidDebugConfigurationProvider())
  );
}

function deactivate() {
  return client ? client.stop() : undefined;
}

module.exports = { activate, deactivate };
