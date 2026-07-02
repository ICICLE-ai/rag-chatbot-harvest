import { useChat } from '@/context/ChatContext';
import { useTheme } from '@/context/ThemeContext';
import { Ionicons } from '@expo/vector-icons';
import { useEffect, useRef, useState } from 'react';
import { Animated, Modal, StyleSheet, Text, TouchableOpacity, View } from 'react-native';

type StepState = 'pending' | 'active' | 'done' | 'failed';

const STEP_LABELS = ['Establishing WebSocket', 'Verifying connection'];

function StepBar({ state, brand }: { state: StepState; brand: string }) {
  const fill = useRef(new Animated.Value(0)).current;

  useEffect(() => {
    if (state === 'active') {
      // animate to ~60% and hold, suggesting in-progress
      Animated.timing(fill, { toValue: 0.6, duration: 800, useNativeDriver: false }).start();
    } else if (state === 'done' || state === 'failed') {
      Animated.timing(fill, { toValue: 1, duration: 400, useNativeDriver: false }).start();
    } else {
      fill.setValue(0);
    }
  }, [state, fill]);

  const widthInterpolate = fill.interpolate({
    inputRange: [0, 1],
    outputRange: ['0%', '100%'],
  });

  let barColor = brand;
  if (state === 'failed') barColor = '#e53935';
  if (state === 'pending') barColor = 'transparent';

  return (
    <View style={styles.barTrack}>
      <Animated.View style={[styles.barFill, { width: widthInterpolate, backgroundColor: barColor }]} />
    </View>
  );
}

export default function ConnectionModal() {
  const { colors } = useTheme();
  const { connectionStatus, reconnectAttempt, reconnect, verified } = useChat();

  const [visible, setVisible] = useState(true);

  useEffect(() => {
    if (connectionStatus === 'connecting' || connectionStatus === 'reconnecting') {
      setVisible(true);
    }
  }, [connectionStatus]);

  const isFailed = connectionStatus === 'error' || connectionStatus === 'disconnected';
  const isReconnecting = connectionStatus === 'reconnecting';
  const connected = connectionStatus === 'connected';
  const allDone = connected && verified;

  const getStepState = (index: number): StepState => {
    if (isFailed) {
      return index === 0 ? 'failed' : 'pending';
    }
    if (index === 0) {
      return connected ? 'done' : 'active';
    }
    if (!connected) return 'pending';
    return verified ? 'done' : 'active';
  };

  let title = 'Connecting...';
  let titleColor = colors.textPrimary;
  if (allDone) {
    title = 'Connected!';
    titleColor = colors.brand;
  } else if (isFailed) {
    title = 'Connection failed';
    titleColor = '#e53935';
  } else if (isReconnecting) {
    title = `Reconnecting... (attempt ${reconnectAttempt})`;
  }

  const renderStepIcon = (state: StepState) => {
    if (state === 'done') return <Ionicons name="checkmark" size={16} color={colors.brand} />;
    if (state === 'failed') return <Ionicons name="close" size={16} color="#e53935" />;
    return <Text style={{ color: colors.textMuted, fontSize: 14 }}>...</Text>;
  };

  return (
    <Modal visible={visible} transparent animationType="fade">
      <View style={styles.overlay}>
        <View style={[styles.box, { backgroundColor: colors.surface }]}>
          <Text style={[styles.title, { color: titleColor }]}>{title}</Text>

          {STEP_LABELS.map((label, i) => {
            const state = getStepState(i);
            return (
              <View key={label} style={styles.stepBlock}>
                <View style={styles.stepRow}>
                  <Text
                    style={[
                      styles.stepLabel,
                      { color: state === 'pending' ? colors.textMuted : colors.textPrimary },
                    ]}
                  >
                    {label}
                  </Text>
                  {renderStepIcon(state)}
                </View>
                <StepBar state={state} brand={colors.brand} />
              </View>
            );
          })}

          {allDone && (
            <TouchableOpacity
              style={[styles.primaryButton, { backgroundColor: colors.brand }]}
              onPress={() => setVisible(false)}
            >
              <Text style={[styles.primaryButtonText, { color: colors.onBrand }]}>Start chatting</Text>
            </TouchableOpacity>
          )}

          {isFailed && (
            <View style={styles.failedButtons}>
              <TouchableOpacity
                style={[styles.cancelButton, { backgroundColor: '#e53935' }]}
                onPress={() => setVisible(false)}
              >
                <Text style={styles.cancelButtonText}>Cancel</Text>
              </TouchableOpacity>
              <TouchableOpacity
                style={[styles.primaryButton, { backgroundColor: colors.brand, flex: 1, marginTop: 0 }]}
                onPress={() => reconnect()}
              >
                <Text style={[styles.primaryButtonText, { color: colors.onBrand }]}>Try again</Text>
              </TouchableOpacity>
            </View>
          )}

          {!allDone && !isFailed && (
            <Text style={[styles.waitText, { color: colors.textSecondary }]}>Please wait...</Text>
          )}
        </View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  overlay: {
    flex: 1,
    backgroundColor: 'rgba(0,0,0,0.6)',
    alignItems: 'center',
    justifyContent: 'center',
    padding: 24,
  },
  box: {
    width: '100%',
    maxWidth: 320,
    borderRadius: 16,
    padding: 24,
  },
  title: {
    fontSize: 18,
    fontWeight: '700',
    textAlign: 'center',
    marginBottom: 20,
  },
  stepBlock: {
    marginBottom: 16,
  },
  stepRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: 6,
  },
  stepLabel: {
    fontSize: 14,
    fontWeight: '500',
  },
  barTrack: {
    height: 6,
    borderRadius: 3,
    backgroundColor: 'rgba(255,255,255,0.08)',
    overflow: 'hidden',
  },
  barFill: {
    height: '100%',
    borderRadius: 3,
  },
  primaryButton: {
    borderRadius: 20,
    paddingVertical: 12,
    alignItems: 'center',
    marginTop: 8,
  },
  primaryButtonText: {
    fontSize: 14,
    fontWeight: '600',
  },
  failedButtons: {
    flexDirection: 'row',
    gap: 10,
    marginTop: 8,
  },
  cancelButton: {
    borderRadius: 20,
    paddingVertical: 12,
    paddingHorizontal: 24,
    alignItems: 'center',
  },
  cancelButtonText: {
    fontSize: 14,
    fontWeight: '600',
    color: '#ffffff',
  },
  waitText: {
    fontSize: 13,
    textAlign: 'center',
    marginTop: 8,
  },
});