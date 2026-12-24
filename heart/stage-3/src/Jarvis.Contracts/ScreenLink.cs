namespace Jarvis.Contracts;

/// <summary>
/// The one line Core gives the screen on its private input when it launches it. The screen answers over the pipe with the secret,
/// which works once, and then both sides send one line of JSON per message.
/// Screen to Core: { id, op, args }, or op "state" to be sent everything again.
/// Core to screen: welcome, state, answer { id, ok, text, data }, show, bye.
/// </summary>
/// <param name="Profile">Folder for the web view's own files.</param>
public sealed record ScreenLaunch(string Pipe, string Secret, string Profile);
