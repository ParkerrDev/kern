#include <gtk/gtk.h>
#include <stdlib.h>
#include <string.h>
#include "selftest.h"

static Todo scene;
static Canvas display;
static GtkWidget *area;
static guint ticking, action_key;
static Clock fraction;
static gint64 last;

static void failed(void) { exit(65); }

static void paint(cairo_t *cr)
{
    draw_scene(&display, &scene);
    PangoLayout *line = pango_cairo_create_layout(cr);
    PangoFontDescription *body = pango_font_description_from_string("Inter, Sans 13px");
    PangoFontDescription *label_font = pango_font_description_from_string("Inter, Sans Medium 12px");
    for (int i = 0; i < display.count; i++) {
        Draw d = display.items[i];
        cairo_set_source_rgb(cr, (d.color>>16)/255., ((d.color>>8)&255)/255., (d.color&255)/255.);
        if (d.kind == RESTORE) {
            cairo_restore(cr);
        } else if (d.kind == CLIP) {
            cairo_save(cr);
            cairo_rectangle(cr, d.x, d.y, d.w, d.h);
            cairo_clip(cr);
        } else if (d.kind == BOX) {
            double r = MIN(d.radius, d.w/2.);
            if (r == 0) {
                cairo_rectangle(cr, d.x, d.y, d.w, d.h);
            } else {
                cairo_new_sub_path(cr);
                cairo_arc(cr, d.x+d.w-r, d.y+r, r, -G_PI_2, 0);
                cairo_arc(cr, d.x+d.w-r, d.y+d.h-r, r, 0, G_PI_2);
                cairo_arc(cr, d.x+r, d.y+d.h-r, r, G_PI_2, G_PI);
                cairo_arc(cr, d.x+r, d.y+r, r, G_PI, 3*G_PI_2);
                cairo_close_path(cr);
            }
            cairo_fill(cr);
        } else {
            pango_layout_set_font_description(line, d.kind == BODY ? body : label_font);
            pango_layout_set_text(line, d.text, -1);
            int h;
            pango_layout_get_pixel_size(line, NULL, &h);
            cairo_move_to(cr, d.x, d.y+(d.h-h)/2.);
            pango_cairo_show_layout(cr, line);
        }
    }
    pango_font_description_free(body);
    pango_font_description_free(label_font);
    g_object_unref(line);
}

static void draw(GtkDrawingArea *widget, cairo_t *cr, int width, int height, gpointer data)
{
    (void)widget; (void)width; (void)height; (void)data;
    paint(cr);
}

static gboolean frame(GtkWidget *widget, GdkFrameClock *clock, gpointer data)
{
    (void)data;
    gint64 now = gdk_frame_clock_get_frame_time(clock);
    advance(&scene, MAX(0, now-last), &fraction);
    last = now;
    gtk_widget_queue_draw(widget);
    if (moving(&scene))
        return G_SOURCE_CONTINUE;
    ticking = 0;
    return G_SOURCE_REMOVE;
}

static void refresh(void)
{
    gtk_widget_queue_draw(area);
    if (moving(&scene) && !ticking) {
        last = g_get_monotonic_time();
        fraction = 0;
        ticking = gtk_widget_add_tick_callback(area, frame, NULL, NULL);
    }
}

static int animate(void)
{
    gboolean enabled;
    g_object_get(gtk_widget_get_settings(area), "gtk-enable-animations", &enabled, NULL);
    return enabled;
}

static void press(GtkGestureClick *g, int count, double x, double y, gpointer data)
{
    (void)count; (void)data;
    gtk_gesture_set_state(GTK_GESTURE(g), GTK_EVENT_SEQUENCE_CLAIMED);
    gtk_widget_grab_focus(area);
    down(&scene, x, y, animate());
    refresh();
}

static void release(GtkGestureClick *g, int count, double x, double y, gpointer data)
{
    (void)g; (void)count; (void)data;
    up(&scene, x, y, animate());
    refresh();
}

static void cancel(GtkGesture *g, GdkEventSequence *sequence, gpointer data)
{
    (void)g; (void)sequence; (void)data;
    cancel_press(&scene);
    refresh();
}

static void motion(GtkEventControllerMotion *controller, double x, double y, gpointer data)
{
    (void)controller; (void)data;
    gtk_widget_set_cursor_from_name(area, hit(&scene, x, y) >= 0 ? "pointer" : "default");
    if (scene.held >= 0) {
        drag(&scene, x, y, animate());
        refresh();
    }
}

static gboolean scroll(GtkEventControllerScroll *controller, double dx, double dy, gpointer data)
{
    (void)dx; (void)data;
    double scale = 40;
#if GTK_CHECK_VERSION(4, 8, 0)
    if (gtk_event_controller_scroll_get_unit(controller) == GDK_SCROLL_UNIT_SURFACE)
        scale = 1;
#else
    (void)controller;
#endif
    wheel(&scene, (int)CLAMP(dy*scale, -3000000, 3000000));
    refresh();
    return TRUE;
}

static gboolean keyboard(GtkEventControllerKey *ctrl, guint k, guint code,
                         GdkModifierType mods, gpointer data)
{
    (void)ctrl; (void)data;
    if (mods & (GDK_CONTROL_MASK | GDK_ALT_MASK | GDK_SUPER_MASK))
        return FALSE;
    if (k == GDK_KEY_Tab || k == GDK_KEY_ISO_Left_Tab)
        key(&scene, mods & GDK_SHIFT_MASK ? -1 : 1, animate());
    else if (k == GDK_KEY_space || k == GDK_KEY_Return || k == GDK_KEY_KP_Enter) {
        if (!action_key) {
            action_key = code;
            key(&scene, 0, animate());
        }
    } else
        return FALSE;
    refresh();
    return TRUE;
}

static void key_up(GtkEventControllerKey *ctrl, guint k, guint code,
                   GdkModifierType mods, gpointer data)
{
    (void)ctrl; (void)k; (void)mods; (void)data;
    if (code == action_key)
        action_key = 0;
}

static void blur(GtkEventControllerFocus *ctrl, gpointer data)
{
    (void)ctrl; (void)data;
    action_key = 0;
    cancel_press(&scene);
    refresh();
}

static void open_window(GtkApplication *app, gpointer data)
{
    (void)data;
    GtkWidget *window = gtk_application_window_new(app);
    gtk_window_set_title(GTK_WINDOW(window), "Todo");
    gtk_window_set_resizable(GTK_WINDOW(window), FALSE);
    area = gtk_drawing_area_new();
    gtk_drawing_area_set_draw_func(GTK_DRAWING_AREA(area), draw, NULL, NULL);
    gtk_widget_set_size_request(area, WIDTH, HEIGHT);
    gtk_widget_set_focusable(area, TRUE);
    GtkGesture *g = gtk_gesture_click_new();
    gtk_gesture_single_set_button(GTK_GESTURE_SINGLE(g), GDK_BUTTON_PRIMARY);
    g_signal_connect(g, "pressed", G_CALLBACK(press), NULL);
    g_signal_connect(g, "released", G_CALLBACK(release), NULL);
    g_signal_connect(g, "cancel", G_CALLBACK(cancel), NULL);
    gtk_widget_add_controller(area, GTK_EVENT_CONTROLLER(g));
    GtkEventController *mouse = gtk_event_controller_motion_new();
    g_signal_connect(mouse, "motion", G_CALLBACK(motion), NULL);
    gtk_widget_add_controller(area, mouse);
    GtkEventController *wheel_events = gtk_event_controller_scroll_new(GTK_EVENT_CONTROLLER_SCROLL_VERTICAL);
    g_signal_connect(wheel_events, "scroll", G_CALLBACK(scroll), NULL);
    gtk_widget_add_controller(area, wheel_events);
    GtkEventController *keys = gtk_event_controller_key_new();
    g_signal_connect(keys, "key-pressed", G_CALLBACK(keyboard), NULL);
    g_signal_connect(keys, "key-released", G_CALLBACK(key_up), NULL);
    gtk_widget_add_controller(area, keys);
    GtkEventController *focus = gtk_event_controller_focus_new();
    g_signal_connect(focus, "leave", G_CALLBACK(blur), NULL);
    gtk_widget_add_controller(area, focus);
    gtk_window_set_child(GTK_WINDOW(window), area);
    gtk_window_set_focus(GTK_WINDOW(window), area);
    gtk_window_present(GTK_WINDOW(window));
}

int main(int argc, char **argv)
{
    if (argc == 2 && !strcmp(argv[1], "--test"))
        return selftest(&scene, &display);
    int timed = 0;
    const char *snap = NULL;
    for (int i = 1; i < argc; i += 2) {
        if (i+1 >= argc)
            return 64;
        if (!strcmp(argv[i], "--snap"))
            snap = argv[i+1];
        else if (!strcmp(argv[i], "--scene") && (!strcmp(argv[i+1], "timed") ||
                                                 !strcmp(argv[i+1], "default")))
            timed = !strcmp(argv[i+1], "timed");
        else
            return 64;
    }
    initialize(&scene, timed);
    if (snap) {
        cairo_surface_t *image = cairo_image_surface_create(CAIRO_FORMAT_RGB24, WIDTH*2, HEIGHT*2);
        cairo_t *cr = cairo_create(image);
        cairo_scale(cr, 2, 2);
        paint(cr);
        cairo_destroy(cr);
        int result = cairo_surface_write_to_png(image, snap);
        cairo_surface_destroy(image);
        return result != CAIRO_STATUS_SUCCESS;
    }
    GtkApplication *app = gtk_application_new("org.kern.RuneTodo", G_APPLICATION_NON_UNIQUE);
    g_signal_connect(app, "activate", G_CALLBACK(open_window), NULL);
    int result = g_application_run(G_APPLICATION(app), 1, argv);
    g_object_unref(app);
    return result;
}
