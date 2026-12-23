// Korean speech to text on this Mac (macOS 26, nothing leaves the computer). voice.py compiles and runs it.
// Usage: transcribe file.wav...   prints one line per file, in order. Exit 3 when the Korean model is not installed.
import AVFoundation
import Speech

@main struct Transcribe {
    static func main() async throws {
        let korean = Locale(identifier: "ko-KR")
        // Only an installed model is used: asking for a missing one would start a download.
        guard await SpeechTranscriber.installedLocales.contains(where: { $0.identifier(.bcp47) == "ko-KR" }) else { exit(3) }
        for path in CommandLine.arguments.dropFirst() {
            let transcriber = SpeechTranscriber(locale: korean, preset: .transcription)
            let analyzer = SpeechAnalyzer(modules: [transcriber])
            async let text = transcriber.results.reduce(into: "") { $0 += String($1.text.characters) }
            if let last = try await analyzer.analyzeSequence(from: AVAudioFile(forReading: URL(fileURLWithPath: path))) {
                try await analyzer.finalizeAndFinish(through: last)
            } else {
                await analyzer.cancelAndFinishNow()
            }
            print(try await text.replacingOccurrences(of: "\n", with: " "))
        }
    }
}
