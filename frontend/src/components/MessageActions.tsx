import { Ionicons } from '@expo/vector-icons';
import * as Clipboard from 'expo-clipboard';
import * as Speech from 'expo-speech';
import { useState } from 'react';
import { Modal, StyleSheet, Text, TextInput, TouchableOpacity, View } from 'react-native';
import IconTooltip from './Icontooltip';

type Props = {
  messageText: string;
  onRegenerate: () => void;
};

export default function MessageActions({ messageText, onRegenerate }: Props) {
  const [feedback, setFeedback] = useState<'up' | 'down' | null>(null);
  const [modalType, setModalType] = useState<'up' | 'down' | null>(null);
  const [feedbackText, setFeedbackText] = useState('');
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [isCopied, setIsCopied] = useState(false);

  const handleCopy = async () => {
    await Clipboard.setStringAsync(messageText);
    setIsCopied(true);
    setTimeout(() => {
      setIsCopied(false);
    }, 1500);
  };

  const handlePlay = () => {
    if (isSpeaking) {
      Speech.stop();
      setIsSpeaking(false);
    } else {
      Speech.speak(messageText, {
        onDone: () => setIsSpeaking(false),
        onStopped: () => setIsSpeaking(false),
      });
      setIsSpeaking(true);
    }
  };

  const openModal = (type: 'up' | 'down') => {
    setModalType(type);
    setFeedbackText('');
  };

  const closeModal = () => {
    setModalType(null);
    setFeedbackText('');
  };

  const submitFeedback = () => {
    if (modalType) {
      setFeedback(modalType);
    }
    closeModal();
  };

  return (
    <>
      <View style={styles.actionsRow}>
        <IconTooltip label="Copy" onPress={handleCopy}>
          <Ionicons
            name={isCopied ? 'checkmark' : 'copy-outline'}
            size={16}
            color={isCopied ? '#4CAF50' : '#999'}
          />
        </IconTooltip>

        <IconTooltip label="Read aloud" onPress={handlePlay}>
          <Ionicons name={isSpeaking ? 'stop-outline' : 'play-outline'} size={16} color="#999" />
        </IconTooltip>

        <IconTooltip label="Give positive feedback" onPress={() => openModal('up')}>
          <Ionicons
            name={feedback === 'up' ? 'thumbs-up' : 'thumbs-up-outline'}
            size={16}
            color={feedback === 'up' ? '#4CAF50' : '#999'}
          />
        </IconTooltip>

        <IconTooltip label="Give negative feedback" onPress={() => openModal('down')}>
          <Ionicons
            name={feedback === 'down' ? 'thumbs-down' : 'thumbs-down-outline'}
            size={16}
            color={feedback === 'down' ? '#e74c3c' : '#999'}
          />
        </IconTooltip>

        <IconTooltip label="Retry" onPress={onRegenerate}>
          <Ionicons name="refresh-outline" size={16} color="#999" />
        </IconTooltip>
      </View>

      <Modal visible={modalType !== null} transparent animationType="fade" onRequestClose={closeModal}>
        <View style={styles.modalOverlay}>
          <View style={styles.modalBox}>
            <Text style={styles.modalTitle}>
              {modalType === 'up' ? 'Give positive feedback' : 'Give negative feedback'}
            </Text>
            <Text style={styles.modalLabel}>Please provide details: (optional)</Text>
            <TextInput
              style={styles.modalInput}
              placeholder={
                modalType === 'up'
                  ? 'What was satisfying about this response?'
                  : 'What was unsatisfying about this response?'
              }
              placeholderTextColor="#666"
              value={feedbackText}
              onChangeText={setFeedbackText}
              multiline
            />
            <View style={styles.modalButtonsRow}>
              <TouchableOpacity style={styles.cancelButton} onPress={closeModal}>
                <Text style={styles.cancelButtonText}>Cancel</Text>
              </TouchableOpacity>
              <TouchableOpacity style={styles.submitButton} onPress={submitFeedback}>
                <Text style={styles.submitButtonText}>Submit</Text>
              </TouchableOpacity>
            </View>
          </View>
        </View>
      </Modal>
    </>
  );
}

const styles = StyleSheet.create({
  actionsRow: {
    flexDirection: 'row',
    gap: 4,
    marginTop: 6,
    paddingLeft: 4,
  },
  modalOverlay: {
    flex: 1,
    backgroundColor: 'rgba(0,0,0,0.6)',
    alignItems: 'center',
    justifyContent: 'center',
    padding: 24,
  },
  modalBox: {
    backgroundColor: '#1e1e1e',
    borderRadius: 12,
    padding: 24,
    width: '100%',
    maxWidth: 480,
  },
  modalTitle: {
    color: 'white',
    fontSize: 18,
    fontWeight: '700',
    marginBottom: 16,
  },
  modalLabel: {
    color: '#aaa',
    fontSize: 13,
    marginBottom: 8,
  },
  modalInput: {
    borderWidth: 1,
    borderColor: '#444',
    borderRadius: 8,
    padding: 12,
    color: 'white',
    minHeight: 90,
    fontSize: 14,
    textAlignVertical: 'top',
  },
  modalButtonsRow: {
    flexDirection: 'row',
    justifyContent: 'flex-end',
    gap: 12,
    marginTop: 20,
  },
  cancelButton: {
    paddingHorizontal: 16,
    paddingVertical: 10,
    borderRadius: 8,
    borderWidth: 1,
    borderColor: '#444',
  },
  cancelButtonText: {
    color: 'white',
    fontSize: 14,
  },
  submitButton: {
    paddingHorizontal: 16,
    paddingVertical: 10,
    borderRadius: 8,
    backgroundColor: '#4CAF50',
  },
  submitButtonText: {
    color: 'white',
    fontSize: 14,
    fontWeight: '600',
  },
});