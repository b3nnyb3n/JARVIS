// Exact endpoint capture. NAudio owns WASAPI; JARVIS owns bounds and lifecycle.
using System;
using System.IO;
using System.Text;
using System.Threading;
using System.Collections.Generic;
using System.Speech.Recognition;
using System.Speech.AudioFormat;
using NAudio.CoreAudioApi;
using NAudio.Wave;
using NAudio.Wave.SampleProviders;

namespace JarvisDictation {
    public interface IInput : IDisposable {
        string Endpoint { get; }
        WaveFormat Format { get; }
        event EventHandler<WaveInEventArgs> DataAvailable;
        event EventHandler<StoppedEventArgs> RecordingStopped;
        void Start();
        void Stop();
    }

    // Constructed only after the owner admits an exact live operation.
    sealed class SelectedInput : IInput {
        MMDeviceEnumerator enumerator;
        MMDevice device;
        WasapiCapture capture;
        public string Endpoint { get { return device.ID; } }
        public WaveFormat Format { get { return capture.WaveFormat; } }
        public event EventHandler<WaveInEventArgs> DataAvailable;
        public event EventHandler<StoppedEventArgs> RecordingStopped;
        public SelectedInput(string id) {
            try {
                enumerator = new MMDeviceEnumerator();
                device = enumerator.GetDevice(id);
                if (device.ID != id || device.State != DeviceState.Active || device.DataFlow != DataFlow.Capture)
                    throw new InvalidOperationException("Selected capture endpoint is unavailable");
                capture = new WasapiCapture(device);
                capture.DataAvailable += (s,e) => { var h=DataAvailable; if(h!=null)h(this,e); };
                capture.RecordingStopped += (s,e) => { var h=RecordingStopped; if(h!=null)h(this,e); };
            } catch { Dispose(); throw; }
        }
        public void Start() { capture.StartRecording(); }
        public void Stop() { capture.StopRecording(); }
        public void Dispose() {
            try { if(capture!=null)capture.Dispose(); }
            finally { try { if(device!=null)device.Dispose(); } finally { if(enumerator!=null)enumerator.Dispose(); } }
        }
    }

    public sealed class Captured : IDisposable {
        public byte[] Bytes;
        public WaveFormat Format;
        public void Dispose() { if(Bytes!=null)Array.Clear(Bytes,0,Bytes.Length); }
    }

    public static class Bridge {
        public const int MaxMilliseconds = 8000;
        public static void ValidateFormat(WaveFormat f) {
            if(f==null || f.SampleRate<8000 || f.SampleRate>192000 || (f.Channels!=1 && f.Channels!=2)
                || (f.Encoding!=WaveFormatEncoding.Pcm && f.Encoding!=WaveFormatEncoding.IeeeFloat)
                || (f.Encoding==WaveFormatEncoding.IeeeFloat ? f.BitsPerSample!=32 :
                    (f.BitsPerSample!=8 && f.BitsPerSample!=16 && f.BitsPerSample!=24 && f.BitsPerSample!=32))
                || f.BlockAlign!=f.Channels*f.BitsPerSample/8 || f.AverageBytesPerSecond!=f.SampleRate*f.BlockAlign)
                throw new InvalidOperationException("Unsupported selected microphone format");
        }

        // The injected seam tests the real bounds/cleanup without constructing an audio client.
        public static Captured Capture(IInput input, string exactId, int milliseconds, WaitHandle cancel, Action started = null) {
            if(input==null)throw new ArgumentNullException("input");
            bool disposed=false;
            try {
                if(cancel==null || milliseconds<1 || milliseconds>MaxMilliseconds || input.Endpoint!=exactId)
                    throw new InvalidOperationException("Exact capture identity and bounded duration required");
                WaveFormat format=input.Format; ValidateFormat(format);
                if(cancel.WaitOne(0))throw new OperationCanceledException();
                int limit=(int)((long)format.SampleRate*milliseconds/1000)*format.BlockAlign;
                using(var buffer=new MemoryStream(limit))
                using(var stopped=new ManualResetEvent(false))
                using(var full=new ManualResetEvent(false)) {
                    object guard=new object(); Exception failure=null; bool stopping=false;
                    EventHandler<WaveInEventArgs> data=(s,e)=> {
                        lock(guard) {
                            try {
                                if(e.BytesRecorded<0 || e.BytesRecorded>e.Buffer.Length || e.BytesRecorded%format.BlockAlign!=0)
                                    throw new InvalidOperationException("Invalid capture packet");
                                int count=Math.Min(e.BytesRecorded,limit-(int)buffer.Length);
                                if(count>0)buffer.Write(e.Buffer,0,count);
                                if(buffer.Length==limit)full.Set();
                            } catch(Exception ex) { failure=ex; full.Set(); }
                        }
                    };
                    EventHandler<StoppedEventArgs> ended=(s,e)=> {
                        lock(guard) { if(e.Exception!=null)failure=e.Exception;
                            else if(!stopping)failure=new InvalidOperationException("Capture stopped before requested completion"); }
                        stopped.Set();
                    };
                    input.DataAvailable+=data; input.RecordingStopped+=ended;
                    try {
                        input.Start();
                        if(started!=null)started();
                        WaitHandle.WaitAny(new WaitHandle[]{cancel,stopped,full},milliseconds);
                        lock(guard)stopping=true;
                        input.Stop();
                        if(!stopped.WaitOne(2000))throw new TimeoutException("Capture stop was not confirmed");
                        if(cancel.WaitOne(0))throw new OperationCanceledException();
                        lock(guard) {
                            if(failure!=null)throw new InvalidOperationException("Capture failed; partial audio discarded",failure);
                            if(buffer.Length==0)throw new InvalidOperationException("No audio received from selected microphone");
                            return new Captured{Bytes=buffer.ToArray(),Format=format};
                        }
                    } finally {
                        // Dispose stops the NAudio worker before callbacks and buffer are released.
                        try { disposed=true; input.Dispose(); }
                        finally {
                            input.DataAvailable-=data; input.RecordingStopped-=ended;
                            Array.Clear(buffer.GetBuffer(),0,(int)buffer.Length);
                        }
                    }
                }
            } finally { if(!disposed)input.Dispose(); }
        }

        public static byte[] Normalize(byte[] bytes, WaveFormat format) {
            ValidateFormat(format);
            if(bytes==null || bytes.Length==0 || bytes.Length%format.BlockAlign!=0 || bytes.Length>(long)format.AverageBytesPerSecond*8)
                throw new InvalidOperationException("Unbounded or partial audio frames");
            using(var input=new MemoryStream(bytes,false))
            using(var raw=new RawSourceWaveStream(input,format))
            using(var output=new MemoryStream()) {
                ISampleProvider samples=raw.ToSampleProvider();
                if(format.Channels==2)samples=new StereoToMonoSampleProvider(samples){LeftVolume=0.5f,RightVolume=0.5f};
                if(format.SampleRate!=16000)samples=new WdlResamplingSampleProvider(samples,16000);
                var pcm=new SampleToWaveProvider16(samples); byte[] block=new byte[4096];
                try {
                    int count;
                    while((count=pcm.Read(block,0,block.Length))>0) {
                        int keep=Math.Min(count,256000-(int)output.Length);
                        if(keep>0)output.Write(block,0,keep);
                        if(output.Length==256000)break;
                    }
                    if(output.Length==0 || output.Length%2!=0)throw new InvalidOperationException("Empty or partial normalized audio");
                    return output.ToArray();
                } finally { Array.Clear(block,0,block.Length); Array.Clear(output.GetBuffer(),0,(int)output.Length); }
            }
        }

        static RecognizerInfo Find(string id,string culture) {
            RecognizerInfo match=null;
            foreach(var info in SpeechRecognitionEngine.InstalledRecognizers())
                if(info.Id==id && info.Culture.Name==culture) {
                    if(match!=null)throw new InvalidOperationException("Ambiguous recognizer identity");
                    match=info;
                }
            if(match==null)throw new InvalidOperationException("Selected recognizer is not visible to this process");
            return match;
        }

        // Also used with generated synthetic PCM; never selects an input device.
        public static Dictionary<string,object> RecognizePcm(byte[] pcm,string recognizer,string culture) {
            if(pcm==null || pcm.Length==0 || pcm.Length>256000 || pcm.Length%2!=0)
                throw new InvalidOperationException("Bounded 16kHz PCM required");
            using(var engine=new SpeechRecognitionEngine(Find(recognizer,culture)))
            using(var stream=new MemoryStream(pcm,false))
            using(var done=new ManualResetEvent(false)) {
                var text=new StringBuilder(); double confidence=0; int count=0; Exception failure=null;
                engine.LoadGrammar(new DictationGrammar());
                engine.SetInputToAudioStream(stream,new SpeechAudioFormatInfo(16000,AudioBitsPerSample.Sixteen,AudioChannel.Mono));
                engine.SpeechRecognized+=(s,e)=> {
                    if(text.Length>0)text.Append(' ');text.Append(e.Result.Text);confidence+=e.Result.Confidence;count++;
                    if(Encoding.UTF8.GetByteCount(text.ToString())>8192) {
                        failure=new InvalidOperationException("Transcript exceeds bound");engine.RecognizeAsyncCancel();
                    }
                };
                engine.RecognizeCompleted+=(s,e)=> { if(e.Error!=null)failure=e.Error; done.Set(); };
                engine.RecognizeAsync(RecognizeMode.Multiple);
                if(!done.WaitOne(15000)) { engine.RecognizeAsyncCancel();done.WaitOne(2000);throw new TimeoutException("Recognition timed out"); }
                if(failure!=null)throw new InvalidOperationException("Recognition failed; transcript discarded",failure);
                return new Dictionary<string,object>{{"text",text.ToString()},{"confidence",count==0?0:confidence/count},
                    {"recognizer",recognizer},{"culture",culture},{"pcm_frames",pcm.Length/2}};
            }
        }

        // Separate selected capture from recognition. Only the owned voice temp
        // directory receives this WAV; the Python owner removes it on every exit.
        public static Dictionary<string,object> CaptureWave(string endpoint) {
            using(var cancel=new ManualResetEvent(false))
            using(var captured=Capture(new SelectedInput(endpoint),endpoint,MaxMilliseconds,cancel,()=>File.WriteAllText("listening.ready","ready"))) {
                byte[] pcm=Normalize(captured.Bytes,captured.Format);
                try {
                    using(var writer=new WaveFileWriter("capture.wav",new WaveFormat(16000,16,1)))writer.Write(pcm,0,pcm.Length);
                    File.WriteAllText("capture.complete","complete");
                    return new Dictionary<string,object>{{"endpoint",endpoint},{"pcm_frames",pcm.Length/2},{"route","wasapi-selected-pcm/1"}};
                } finally { Array.Clear(pcm,0,pcm.Length); }
            }
        }

        public static Dictionary<string,object> Listen(string endpoint,string recognizer,string culture) {
            Find(recognizer,culture); // Fail before opening microphone if exact recognizer is unavailable.
            using(var cancel=new ManualResetEvent(false))
            using(var captured=Capture(new SelectedInput(endpoint),endpoint,MaxMilliseconds,cancel,()=>File.WriteAllText("listening.ready","ready"))) {
                byte[] pcm=Normalize(captured.Bytes,captured.Format);
                try {
                    var result=RecognizePcm(pcm,recognizer,culture);
                    result.Add("endpoint",endpoint);result.Add("route","wasapi-selected-system-speech/1");
                    result.Add("audio_file_saved",false); return result;
                } finally { Array.Clear(pcm,0,pcm.Length); }
            }
        }
    }
}
