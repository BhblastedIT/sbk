import SwiftUI





private struct ChiaveMisuraCorpo: EnvironmentKey { static let defaultValue = false }

extension EnvironmentValues {



    var misuraCorpo: Bool {
        get { self[ChiaveMisuraCorpo.self] }
        set { self[ChiaveMisuraCorpo.self] = newValue }
    }
}



@MainActor
protocol PannelloDerivato: AnyObject {
    var paginaUsaDettaglio: Bool { get }
}
