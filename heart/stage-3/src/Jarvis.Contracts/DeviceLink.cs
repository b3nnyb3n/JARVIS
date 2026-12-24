using System.Security.Cryptography;
using System.Text;

namespace Jarvis.Contracts;

// The seam for the tablet and phone (stage 6). A remote-link add-on carries these messages; it never decides
// who a device is. Each device holds its own ECDSA P-256 key and signs with it, so Core checks the device and
// not the carrier. Signatures are SHA-256 in the r||s form that a browser's WebCrypto produces.

/// <summary>Core's first message on a new link connection. The nonce is used in every proof on it.</summary>
public sealed record LinkHello(int Version, string Nonce);

public sealed record PairRequest(int Version, string Code, string DeviceName, string PublicKey, string Signature);
public sealed record PairReply(bool Ok, long DeviceId, string Reason);

public sealed record IdentifyRequest(int Version, long DeviceId, string Signature);
public sealed record IdentifyReply(bool Ok, long StopCounter, string Reason);

/// <summary>Sequence must rise with every message on the connection, so a copied message is refused.</summary>
public sealed record DeviceRequest(long Sequence, ActionRequest Action, string Signature);
public sealed record DeviceStop(long Sequence, string Signature);

public sealed record CutOffNotice(string LinkConnection, long DeviceId, string Reason);

/// <summary>Core's side. The add-on calls these for each device connection it carries.</summary>
public interface IDeviceLinkCore
{
    LinkHello Open(string linkConnection);
    PairReply Pair(string linkConnection, PairRequest request);
    IdentifyReply Identify(string linkConnection, IdentifyRequest request);
    ActionReply Request(string linkConnection, DeviceRequest request);
    /// <summary>Stop all from a device. Null means refused.</summary>
    StopReport? Stop(string linkConnection, DeviceStop request);
    void Closed(string linkConnection);
}

/// <summary>The add-on's side. Core calls these.</summary>
public interface IRemoteLink
{
    string Name { get; }
    /// <summary>Close this connection now, with its live media.</summary>
    void CutOff(CutOffNotice notice);
    /// <summary>Tell the device to stop. True only when the device itself answered.</summary>
    Task<bool> StopNotice(string linkConnection, long stopCounter);
}

/// <summary>The exact bytes a device signs, shared by both ends.</summary>
public static class DeviceProof
{
    public static byte[] Pair(string nonce, string code, string name, string publicKey) =>
        Bytes("jarvis-pair", nonce, code, name, publicKey);

    public static byte[] Identify(string nonce, long deviceId) => Bytes("jarvis-identify", nonce, deviceId.ToString());

    public static byte[] Request(string nonce, long sequence, ActionRequest a) =>
        Bytes("jarvis-request", nonce, sequence.ToString(), a.RequestNo, a.ClaimedCaller ?? "", a.Command.ToString(),
            a.EffectVersion.ToString(), a.Account, a.Target, a.Inputs, a.StopSeen.ToString(), a.MaxCostMicros?.ToString() ?? "none");

    public static byte[] Stop(string nonce, long sequence) => Bytes("jarvis-stop", nonce, sequence.ToString());

    /// <summary>Length before each part, so two different messages can never give the same bytes.</summary>
    public static byte[] Bytes(params string[] parts)
    {
        var sb = new StringBuilder("v1");
        foreach (var p in parts) sb.Append('\n').Append(Encoding.UTF8.GetByteCount(p)).Append(':').Append(p);
        return Encoding.UTF8.GetBytes(sb.ToString());
    }

    public static bool Verify(string publicKey, byte[] data, string signature)
    {
        try
        {
            using var key = ECDsa.Create();
            key.ImportSubjectPublicKeyInfo(Convert.FromBase64String(publicKey), out _);
            return key.KeySize == 256 && key.VerifyData(data, Convert.FromBase64String(signature), HashAlgorithmName.SHA256);
        }
        catch (Exception e) when (e is CryptographicException or FormatException) { return false; }
    }
}
