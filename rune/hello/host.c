/* Linux window for Rune hello. view.kn owns the switch and its spring. */
#include <gtk/gtk.h>
#include <limits.h>
#include <stdlib.h>

extern int kern_run(const long long *args, long long *result);

enum Event { TICK, CLICK, SPACE, ENTER, ACTIVATE };
enum Field { ON, POSITION, SPEED, LEFT, TOP, KNOB_X, HIT, CHECKED, TARGET };
enum { WIDTH = 320, HEIGHT = 200, HZ = 60, UNITS = 10000 };
enum { TRACK_W = 38, TRACK_H = 22, RADIUS = TRACK_H / 2, KNOB_RADIUS = 9 };
/* The focus stroke extends four points. Reserve one more for fractional origins. */
enum { PAD = 5 };

typedef struct {
    GtkDrawingArea parent;
    GtkWidget *caption;
    long long on, position, speed;
    double left, top;
    gint64 last_frame, remainder;
    guint tick_id, key;
    gboolean pressed;
} Lights;

typedef GtkDrawingAreaClass LightsClass;
G_DEFINE_TYPE(Lights, lights, GTK_TYPE_DRAWING_AREA)

static long long query(const Lights *s, enum Event event, enum Field field, int x, int y)
{
    const long long args[] = {s->on, s->position, s->speed, event, field, x, y};
    long long result;
    if (kern_run(args, &result) != 0 || result == LLONG_MIN) {
        g_printerr("Rune hello rejected event %d, field %d\n", event, field);
        exit(EXIT_FAILURE);
    }
    return result;
}

static void update(Lights *s, enum Event event, int x, int y)
{
    /* All three fields must refer to the same frame. */
    long long on = query(s, event, ON, x, y);
    long long position = query(s, event, POSITION, x, y);
    long long speed = query(s, event, SPEED, x, y);
    s->on = on;
    s->position = position;
    s->speed = speed;
}

static void announce(Lights *s)
{
    long long checked = query(s, ACTIVATE, CHECKED, 0, 0);
    gtk_accessible_update_state(GTK_ACCESSIBLE(s), GTK_ACCESSIBLE_STATE_CHECKED,
                                checked ? GTK_ACCESSIBLE_TRISTATE_TRUE
                                        : GTK_ACCESSIBLE_TRISTATE_FALSE, -1);
}

static gboolean moving(const Lights *s)
{
    return s->speed != 0 || s->position != query(s, ACTIVATE, TARGET, 0, 0);
}

static gboolean frame(GtkWidget *widget, GdkFrameClock *clock, gpointer data)
{
    Lights *s = data;
    gint64 now = gdk_frame_clock_get_frame_time(clock);
    /* Carry fractional ticks across refreshes. Cap catch-up after a pause. */
    s->remainder += HZ * CLAMP(now - s->last_frame, 0, G_USEC_PER_SEC);
    s->last_frame = now;
    int steps = s->remainder / G_USEC_PER_SEC;
    s->remainder %= G_USEC_PER_SEC;
    for (int i = 0; i < steps && moving(s); ++i)
        update(s, TICK, 0, 0);
    if (steps)
        gtk_widget_queue_draw(widget);
    if (moving(s))
        return G_SOURCE_CONTINUE;
    s->tick_id = 0;
    return G_SOURCE_REMOVE;
}

static void dispatch(Lights *s, enum Event event, int x, int y)
{
    GtkWidget *widget = GTK_WIDGET(s);
    update(s, event, x, y);
    announce(s);
    gboolean animate;
    g_object_get(gtk_widget_get_settings(widget), "gtk-enable-animations", &animate, NULL);
    if (!animate) {
        s->position = query(s, ACTIVATE, TARGET, 0, 0);
        s->speed = 0;
    } else if (!s->tick_id) {
        s->last_frame = g_get_monotonic_time();
        s->remainder = 0;
        s->tick_id = gtk_widget_add_tick_callback(widget, frame, s, NULL);
    }
    gtk_widget_queue_draw(s->caption);
    gtk_widget_queue_draw(widget);
}

/* rune-core dark theme and blue accent converted from OKLCH to sRGB. */
static void accent(cairo_t *cr)
{
    cairo_set_source_rgb(cr, 0.261663, 0.572092, 0.970196);
}

static void caption(GtkDrawingArea *area, cairo_t *cr, int width, int height, gpointer data)
{
    Lights *s = data;
    (void)height;
    cairo_set_source_rgb(cr, 0.069670, 0.073178, 0.080390);
    cairo_paint(cr);
    PangoLayout *label = gtk_widget_create_pango_layout(GTK_WIDGET(area),
                                                        s->on ? "Lights on" : "Lights off");
    PangoFontDescription *font = pango_font_description_from_string("Inter, Sans Semi-Bold 13px");
    pango_layout_set_font_description(label, font);
    pango_font_description_free(font);
    int w, h;
    pango_layout_get_size(label, &w, &h);
    cairo_move_to(cr, (width - (double)w / PANGO_SCALE) / 2,
                  s->top - 16 - (13 * 1.25 + (double)h / PANGO_SCALE) / 2);
    cairo_set_source_rgb(cr, 0.937241, 0.941239, 0.949427);
    pango_cairo_show_layout(cr, label);
    g_object_unref(label);
}

static void capsule(cairo_t *cr, double radius)
{
    cairo_arc(cr, TRACK_W - RADIUS, RADIUS, radius, -G_PI_2, G_PI_2);
    cairo_arc(cr, RADIUS, RADIUS, radius, G_PI_2, 3 * G_PI_2);
    cairo_close_path(cr);
}

static void track(GtkDrawingArea *area, cairo_t *cr, int width, int height, gpointer data)
{
    Lights *s = data;
    (void)width;
    (void)height;
    /* Paint and hit testing share the same whole-point origin. */
    cairo_translate(cr, PAD, PAD);
    if (gtk_widget_has_visible_focus(GTK_WIDGET(area))) {
        capsule(cr, RADIUS + 3);
        accent(cr);
        cairo_set_line_width(cr, 2);
        cairo_stroke(cr);
    }
    capsule(cr, RADIUS);
    if (s->on)
        accent(cr);
    else
        cairo_set_source_rgba(cr, 1, 1, 1, 0.085);
    cairo_fill(cr);
    double knob = (double)query(s, ACTIVATE, KNOB_X, 0, 0) / UNITS;
    cairo_arc(cr, knob + KNOB_RADIUS, RADIUS, KNOB_RADIUS, 0, 2 * G_PI);
    cairo_set_source_rgb(cr, 0.980256, 0.980256, 0.980256);
    cairo_fill(cr);
    if (s->pressed && (gtk_widget_get_state_flags(GTK_WIDGET(area)) & GTK_STATE_FLAG_PRELIGHT)) {
        capsule(cr, RADIUS);
        cairo_set_source_rgba(cr, 0, 0, 0, 0.13);
        cairo_fill(cr);
    }
}

static gboolean contains(GtkWidget *widget, double x, double y)
{
    Lights *s = (Lights *)widget;
    if (!(x >= PAD && y >= PAD && x < PAD + TRACK_W && y < PAD + TRACK_H))
        return FALSE;
    return query(s, ACTIVATE, HIT, (int)s->left + (int)x - PAD,
                 (int)s->top + (int)y - PAD) == 1;
}

static void press(GtkGestureClick *gesture, int count, double x, double y, Lights *s)
{
    (void)count;
    if (!contains(GTK_WIDGET(s), x, y))
        return;
    gtk_gesture_set_state(GTK_GESTURE(gesture), GTK_EVENT_SEQUENCE_CLAIMED);
    gtk_widget_grab_focus(GTK_WIDGET(s));
    s->pressed = TRUE;
    gtk_widget_queue_draw(GTK_WIDGET(s));
}

static void cancel(GtkGesture *gesture, GdkEventSequence *sequence, Lights *s)
{
    (void)gesture;
    (void)sequence;
    s->pressed = FALSE;
    gtk_widget_queue_draw(GTK_WIDGET(s));
}

static void release(GtkGestureClick *gesture, int count, double x, double y, Lights *s)
{
    (void)count;
    gboolean click = s->pressed && contains(GTK_WIDGET(s), x, y);
    cancel(GTK_GESTURE(gesture), NULL, s);
    if (click)
        dispatch(s, CLICK, (int)s->left + (int)x - PAD, (int)s->top + (int)y - PAD);
}

static gboolean key_down(GtkEventControllerKey *controller, guint key, guint code,
                         GdkModifierType mods, Lights *s)
{
    (void)controller;
    if (mods & (GDK_CONTROL_MASK | GDK_ALT_MASK | GDK_SUPER_MASK))
        return FALSE;
    gboolean space = key == GDK_KEY_space || key == GDK_KEY_KP_Space;
    if (!space && key != GDK_KEY_Return && key != GDK_KEY_KP_Enter)
        return FALSE;
    if (!s->key) {
        s->key = code;
        dispatch(s, space ? SPACE : ENTER, 0, 0);
    }
    return TRUE;
}

static void key_up(GtkEventControllerKey *controller, guint key, guint code,
                   GdkModifierType mods, Lights *s)
{
    (void)controller;
    (void)key;
    (void)mods;
    if (s->key == code)
        s->key = 0;
}

static void state_changed(GtkWidget *widget, GtkStateFlags previous, Lights *s)
{
    (void)previous;
    if (!gtk_widget_has_focus(widget))
        s->key = 0;
    gtk_widget_queue_draw(widget);
}

static void activate(Lights *s, gpointer data)
{
    (void)data;
    dispatch(s, ACTIVATE, 0, 0);
}

static void lights_class_init(LightsClass *klass)
{
    GtkWidgetClass *widget = GTK_WIDGET_CLASS(klass);
    widget->contains = contains;
    gtk_widget_class_set_accessible_role(widget, GTK_ACCESSIBLE_ROLE_SWITCH);
    guint id = g_signal_new("activate", G_TYPE_FROM_CLASS(klass), G_SIGNAL_RUN_LAST | G_SIGNAL_ACTION,
                            0, NULL, NULL, NULL, G_TYPE_NONE, 0);
    gtk_widget_class_set_activate_signal(widget, id);
}

static void lights_init(Lights *s)
{
    GtkWidget *widget = GTK_WIDGET(s);
    s->left = (double)query(s, ACTIVATE, LEFT, 0, 0) / UNITS;
    s->top = (double)query(s, ACTIVATE, TOP, 0, 0) / UNITS;
    gtk_widget_set_size_request(widget, TRACK_W + 2 * PAD, TRACK_H + 2 * PAD);
    gtk_drawing_area_set_draw_func(GTK_DRAWING_AREA(s), track, s, NULL);
    gtk_widget_set_focusable(widget, TRUE);
    gtk_widget_set_cursor_from_name(widget, "pointer");
    gtk_accessible_update_property(GTK_ACCESSIBLE(s), GTK_ACCESSIBLE_PROPERTY_LABEL, "Lights", -1);
    announce(s);
    g_signal_connect(widget, "activate", G_CALLBACK(activate), NULL);
    g_signal_connect(widget, "state-flags-changed", G_CALLBACK(state_changed), s);
    GtkGesture *click = gtk_gesture_click_new();
    gtk_gesture_single_set_button(GTK_GESTURE_SINGLE(click), GDK_BUTTON_PRIMARY);
    g_signal_connect(click, "pressed", G_CALLBACK(press), s);
    g_signal_connect(click, "released", G_CALLBACK(release), s);
    g_signal_connect(click, "cancel", G_CALLBACK(cancel), s);
    gtk_widget_add_controller(widget, GTK_EVENT_CONTROLLER(click));
    GtkEventController *keys = gtk_event_controller_key_new();
    g_signal_connect(keys, "key-pressed", G_CALLBACK(key_down), s);
    g_signal_connect(keys, "key-released", G_CALLBACK(key_up), s);
    gtk_widget_add_controller(widget, keys);
}

static void open_window(GtkApplication *app, gpointer data)
{
    (void)data;
    GtkWidget *window = gtk_application_window_new(app);
    gtk_window_set_title(GTK_WINDOW(window), "Hello");
    gtk_window_set_resizable(GTK_WINDOW(window), FALSE);
    GtkWidget *scene = gtk_fixed_new();
    Lights *s = g_object_new(lights_get_type(), NULL);
    s->caption = g_object_new(GTK_TYPE_DRAWING_AREA, "accessible-role",
                              GTK_ACCESSIBLE_ROLE_PRESENTATION, NULL);
    gtk_widget_set_size_request(s->caption, WIDTH, HEIGHT);
    gtk_drawing_area_set_draw_func(GTK_DRAWING_AREA(s->caption), caption, s, NULL);
    gtk_fixed_put(GTK_FIXED(scene), s->caption, 0, 0);
    gtk_fixed_put(GTK_FIXED(scene), GTK_WIDGET(s), (int)s->left - PAD, (int)s->top - PAD);
    gtk_window_set_child(GTK_WINDOW(window), scene);
    gtk_window_set_focus(GTK_WINDOW(window), GTK_WIDGET(s));
    gtk_window_present(GTK_WINDOW(window));
}

int main(int argc, char **argv)
{
    GtkApplication *app = gtk_application_new("org.kern.RuneHello", G_APPLICATION_NON_UNIQUE);
    g_signal_connect(app, "activate", G_CALLBACK(open_window), NULL);
    int status = g_application_run(G_APPLICATION(app), argc, argv);
    g_object_unref(app);
    return status;
}
