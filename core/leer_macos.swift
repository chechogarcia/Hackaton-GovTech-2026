// Solo para desarrollo en Mac. Los bytes entran por stdin, sin archivos temporales.
import Foundation
import PDFKit
import Vision

let bytes = FileHandle.standardInput.readDataToEndOfFile()
func leer(_ imagen: CGImage) -> String {
    for nivel in [VNRequestTextRecognitionLevel.accurate, .fast] {
        let solicitud = VNRecognizeTextRequest()
        solicitud.recognitionLanguages = ["es-ES"]
        solicitud.recognitionLevel = nivel
        do {
            try VNImageRequestHandler(cgImage: imagen).perform([solicitud])
            let lineas = (solicitud.results ?? []).compactMap { $0.topCandidates(1).first?.string }
            if !lineas.isEmpty { return lineas.joined(separator: "\n") }
        } catch { continue }
    }
    return ""
}
if bytes.starts(with: Data("%PDF-".utf8)) {
    guard let pdf = PDFDocument(data: bytes), !pdf.isLocked else { exit(1) }
    for i in 0..<min(6, pdf.pageCount) {
        guard let hoja = pdf.page(at: i) else { exit(1) }
        var texto = hoja.string ?? ""
        if texto.count < 40 {
            let miniatura = hoja.thumbnail(of: NSSize(width: 1700, height: 2200), for: .mediaBox)
            if let imagen = miniatura.cgImage(forProposedRect: nil, context: nil, hints: nil) {
                let lectura = leer(imagen)
                if !lectura.isEmpty { texto = lectura }
            }
        }
        print(texto.replacingOccurrences(of: "\u{c}", with: " "), terminator: "\u{c}")
    }
} else if let origen = CGImageSourceCreateWithData(bytes as CFData, nil),
          let imagen = CGImageSourceCreateImageAtIndex(origen, 0, nil) {
    print(leer(imagen))
} else { exit(1) }
