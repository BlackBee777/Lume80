pragma Singleton
import QtQuick

// Тексты в коде русские, перевод лежит в lang/en.json. Пустой словарь значит русский.
QtObject {
    property var words: ({})
    function t(text) { return words[text] ?? text }
}
