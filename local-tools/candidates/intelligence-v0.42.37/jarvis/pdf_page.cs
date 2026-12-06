// Build once with the Windows SDK Windows.winmd and framework references System.Runtime,
// System.Runtime.WindowsRuntime, System.Runtime.InteropServices.WindowsRuntime and System.Web.Extensions.
// The shipped helper accepts a physical page and installed OCR language. It only reads or
// creates the fixed filenames within the caller's fresh, single-use working directory.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;
using Windows.Data.Pdf;
using Windows.Globalization;
using Windows.Graphics.Imaging;
using Windows.Media.Ocr;
using Windows.Storage;
using Windows.Storage.Streams;

internal static class SelectedPdfPage
{
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    internal struct SystemVersion {
        public int Size, Major, Minor, Build, Platform;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 128)] public string ServicePack;
    }
    [DllImport("ntdll.dll", CharSet = CharSet.Unicode)]
    static extern int RtlGetVersion(ref SystemVersion version);

    static string WindowsVersion() {
        var version = new SystemVersion();
        version.Size = Marshal.SizeOf(version);
        if (RtlGetVersion(ref version) != 0) throw new InvalidOperationException("Windows build is unavailable.");
        return String.Format(CultureInfo.InvariantCulture, "{0}.{1}.{2}.0",version.Major,version.Minor,version.Build);
    }
    static string Digest(byte[] bytes) {
        using (var sha = SHA256.Create()) {
            return BitConverter.ToString(sha.ComputeHash(bytes)).Replace("-", "").ToLowerInvariant();
        }
    }
    static void WriteNew(string filename, byte[] bytes) {
        using (var output = new FileStream(filename, FileMode.CreateNew, FileAccess.Write, FileShare.None)) {
            output.Write(bytes, 0, bytes.Length);
        }
    }
    static bool Finite(double n) { return !Double.IsNaN(n) && !Double.IsInfinity(n); }

    static void ReadPage(int pageNumber, string languageTag) {
        string inputPath = Path.GetFullPath("original.pdf");
        long sourceBytes = new FileInfo(inputPath).Length;
        if (sourceBytes < 1 || sourceBytes > 64L * 1024 * 1024) throw new ArgumentException("PDF exceeds the worker input limit.");
        string sourceDigest = Digest(File.ReadAllBytes(inputPath));
        var file = StorageFile.GetFileFromPathAsync(inputPath).AsTask().GetAwaiter().GetResult();
        var pdf = PdfDocument.LoadFromFileAsync(file).AsTask().GetAwaiter().GetResult();
        if (pageNumber > pdf.PageCount) throw new ArgumentException("Selected physical page exceeds the PDF page count (" + pdf.PageCount + ").");
        var engine = OcrEngine.TryCreateFromLanguage(new Language(languageTag));
        if (engine == null || !String.Equals(engine.RecognizerLanguage.LanguageTag,languageTag,StringComparison.OrdinalIgnoreCase)) {
            throw new ArgumentException("The selected local OCR language is unavailable.");
        }
        var limit = Math.Min(2400, (int)OcrEngine.MaxImageDimension);
        if (limit < 1) throw new InvalidOperationException("OCR raster limit is unavailable.");
        using (var page = pdf.GetPage((uint)(pageNumber - 1)))
        using (var stream = new InMemoryRandomAccessStream()) {
            var size = page.Size;
            if (size.Width <= 0 || size.Height <= 0 || !Finite(size.Width) || !Finite(size.Height)) {
                throw new ArgumentException("Invalid PDF page dimensions.");
            }
            var scale = Math.Min(2.25, limit / Math.Max(size.Width,size.Height));
            var options = new PdfPageRenderOptions {
                DestinationWidth=(uint)Math.Max(1,Math.Round(size.Width * scale)),
                DestinationHeight=(uint)Math.Max(1,Math.Round(size.Height * scale)),
                BitmapEncoderId=BitmapEncoder.PngEncoderId
            };
            page.RenderToStreamAsync(stream, options).AsTask().GetAwaiter().GetResult();
            if (stream.Size < 1 || stream.Size > 24UL * 1024 * 1024) throw new ArgumentException("Rendered PNG exceeds the output limit.");
            stream.Seek(0);
            byte[] png = new byte[(int)stream.Size];
            using (var reader = new DataReader(stream)) {
                try {
                    var read = reader.LoadAsync((uint)png.Length).AsTask().GetAwaiter().GetResult();
                    if (read != png.Length) throw new EndOfStreamException("Incomplete page PNG.");
                    reader.ReadBytes(png);
                } finally { reader.DetachStream(); }
            }
            stream.Seek(0);
            var decoder = BitmapDecoder.CreateAsync(stream).AsTask().GetAwaiter().GetResult();
            if (decoder.PixelWidth < 1 || decoder.PixelHeight < 1 || decoder.PixelWidth > limit || decoder.PixelHeight > limit) {
                throw new ArgumentException("Rendered page exceeds the OCR dimension limit.");
            }
            OcrResult result;
            using (var bitmap = decoder.GetSoftwareBitmapAsync().AsTask().GetAwaiter().GetResult()) {
                result = engine.RecognizeAsync(bitmap).AsTask().GetAwaiter().GetResult();
            }
            var lines = new List<object>();
            var words = new List<object>();
            foreach (var line in result.Lines) {
                if (lines.Count >= 8192) throw new ArgumentException("OCR exceeds the line limit.");
                int number = lines.Count + 1;
                lines.Add(new { line=number, text=line.Text });
                foreach (var word in line.Words) {
                    if (words.Count >= 20000) throw new ArgumentException("OCR exceeds the word limit.");
                    var box = word.BoundingRect;
                    words.Add(new { line=number, text=word.Text, x=box.X, y=box.Y, width=box.Width, height=box.Height });
                }
            }
            var metadata = new {
                schema="jarvis.pdf-page-ocr/1", status=words.Count > 0 ? "recognized" : "empty",
                page=pageNumber, page_count=pdf.PageCount, width_px=decoder.PixelWidth, height_px=decoder.PixelHeight,
                source_bytes=sourceBytes, source_sha256=sourceDigest, render_sha256=Digest(png),
                renderer="Windows.Data.Pdf.PdfPage.RenderToStreamAsync", ocr_engine="Windows.Media.Ocr.OcrEngine",
                language=engine.RecognizerLanguage.LanguageTag, coordinate_space="top-left-pixels",
                raw_text=result.Text, lines=lines, words=words, text_angle=result.TextAngle, confidence=(double?)null,
                windows_build=WindowsVersion(), powershell=(string)null, host_runtime="Microsoft .NET Framework CLR " + Environment.Version
            };
            var json = new JavaScriptSerializer { MaxJsonLength=6*1024*1024 }.Serialize(metadata);
            var encoded = new UTF8Encoding(false, true).GetBytes(json);
            if (encoded.Length > 6*1024*1024) throw new ArgumentException("Page metadata exceeds the response limit.");
            WriteNew("page.png",png);
            WriteNew("result.json",encoded);
        }
    }
    [MTAThread]
    static int Main(string[] args) {
        try {
            int page;
            if (args.Length != 2 || !Int32.TryParse(args[0], NumberStyles.None, CultureInfo.InvariantCulture, out page)
                    || page < 1 || !Regex.IsMatch(args[1], @"\A[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8}){0,6}\z")) {
                throw new ArgumentException("Select a positive page and installed language.");
            }
            ReadPage(page,args[1]);
            return 0;
        } catch (Exception error) {
            string detail = error.GetBaseException().Message;
            Console.Error.WriteLine(detail.Substring(0, Math.Min(500,detail.Length)));
            return 2;
        }
    }
}
